// Gimme Some Slack core: Verse-free (see CordMath.cs header).
// Orchestration of nodal.build_nodal for phase 1a: reduce -> plan -> lay, cached per edge.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.Core
{
    public enum DecalKind { Plug, JunctionTape, JunctionTin, StubWall, StubRock, PowerStrip, FrayDead, FrayLive, PowerStripDark, CableTie, PlugTop, WallOutlet }

    /// <summary>A decal's drawn height over its width. The power strip's art is 64x32 lit AND dark (GPT source read 2026-10-06
    /// A19: the dark strip drew at aspect 1, twice as tall as the lit one).</summary>
    public static class DecalAspect
    {
        public static float Of(DecalKind k) => k == DecalKind.PowerStrip || k == DecalKind.PowerStripDark ? 0.5f : 1f;
    }

    /// <summary>What a pile (tangle) and a device stub are built from (owner review 2026-10-04 B1/B2/B13/B15): power strips
    /// only for the modern extension-cord look; every other look plugs its cables into many + and T junction boxes.</summary>
    public enum PileArt { Junctions, Strips }

    public struct CordDecal
    {
        public DecalKind Kind;
        internal V2 Pos;
        /// <summary>Radians, 0 = +X; the art's long axis points along it.</summary>
        public double Angle;
        public double Scale;
        /// <summary>Extra scale along the art's own X axis (0 = none): the rock-entry hole is foreshortened as if cut
        /// into an angled face (owner review 2026-10-04 B4).</summary>
        public double Squash;
        /// <summary>A live fray that rides the whipping tail: printed statically only with whip off.</summary>
        public bool OnWhip;
        /// <summary>Round 4: the art sub-rectangle printed (u along art X, v along art Z); U1 = 0 means the whole canvas. A wall
        /// plate prints only its plate, never the art's own curl of cord (WallMount).</summary>
        public double U0, U1, V0, V1;
        /// <summary>Drawn over the wall-face decals (owner 2026-11-09: a plug seated on an east/west wall outlet covers its three prongs).</summary>
        public bool OverFace;
        /// <summary>A wall outlet with a plug seated in it: printed from the plugged art, no receptacle outline left to peek out beside
        /// the plug's head (owner 2026-11-09 "Yes all": the tabs beside the east/west wall plugs).</summary>
        public bool Plugged;
        /// <summary>A + box drawn with only these arms, bits in the art's own frame (+X 1, +Z 2, -X 4, -Z 8); 0 = all four. The device stub's
        /// box carries one cord, so it draws only the arm that cord leaves by (bar cords_join_stubs_on_position_and_slope: no stub drawn
        /// bare while its piece has a cord): CordMaterials.OnePortBox, art Junction_X_p4.</summary>
        public int Ports;
        internal CordDecal(DecalKind k, V2 p, double a, double s) { Kind = k; Pos = p; Angle = a; Scale = s; OnWhip = false; Squash = 0; U0 = U1 = V0 = V1 = 0; OverFace = false; Plugged = false; Ports = 0; }
        public bool Cropped => U1 > 0;
        public double ScaleX => Scale * (Squash > 0 ? Squash : 1);
    }

    public sealed class CordStrand
    {
        /// <summary>This strand drawn along <paramref name="pts"/> (the twin pass's ~twin shape), its other fields shared.</summary>
        internal CordStrand With(List<V2> pts) { var s = (CordStrand)MemberwiseClone(); s.Pts = pts; s.Lay += "+twin"; return s; }
        /// <summary>The same, with the tied loops of that shape's own cord (<see cref="LaidPiece.TwinTies"/>): the lead's tie arcs name arcs of the lead's own cord, not the twin's.</summary>
        internal CordStrand With(List<V2> pts, List<CordTie> ties) { CordStrand s = With(pts); s.Ties = ties; return s; }
        internal List<V2> Pts;
        /// <summary>0..1 texture phase so parallel cords do not show the same wear.</summary>
        public double S0;
        /// <summary>A hanging wall-terminal tail: drawn over the wall face, exempt from the floor rule.</summary>
        public bool OverFace;
        /// <summary>The slack could not be laid clear of obstacles; this is the planned centreline.</summary>
        public bool FellBack;
        /// <summary>Times this strand goes under a door its route does not run through (<see cref="CordShape.DoorStrays"/>). Laying avoids it; the probe reads what is left.</summary>
        public int DoorStrays;
        /// <summary>Points at the start / end of Pts that form a live terminal's whipping tail (phase 1b
        /// B3): the section layer leaves them out of the static mesh while whipping is on, and the map
        /// component draws them bent per frame. 0 = no tail.</summary>
        public int WhipA, WhipB;
        /// <summary>How <see cref="CordLiveEnd"/> laid this strand's live cut end at its start / end (null: no live end there, or the lay was off): the
        /// sweep check and the census read it.</summary>
        internal CordLiveEnd.Result LiveLaidA, LiveLaidB;
        /// <summary>A lifted piece (wall-hanging tail). Wind never moves it (owner 2026-11-16: wind sway is for pole wires only).</summary>
        public bool Lifted;
        /// <summary>Rope-settle diagnostics (phase 1b B1); null when the strand was not settled.</summary>
        internal SettleStats Settle;
        /// <summary>Dive-through: this strand's start (DiveA) / end (DiveB) is where the cord dives under a barrier or comes
        /// back up, not one of its edge's ends. End art (plugs, frays, whip tails) never goes there.</summary>
        public bool DiveA, DiveB;
        /// <summary>The tied strain-relief loops at this strand's plugs (<see cref="CordPlugExit"/>): each loop's arc along Pts is the north star's own coil, not a bend
        /// (CordShapeAudit leaves it out); null when the strand has none.</summary>
        internal List<CordTie> Ties;
        /// <summary>Which of the builder's lays drew this strand (nub, joint, hop, routed, fell, dive): the geometry check names it beside a strand it refuses.</summary>
        internal string Lay;
    }

    /// <summary>A small closed loop a cord makes just past its plug, held by a tie band where it crosses itself (owner 2026-11-08: "a tight wire-tied strain-relief LOOP").
    /// S0..S1: the loop's arc along the strand's Pts (cells from Pts[0]); At / Angle: the band, across the crossing.</summary>
    internal struct CordTie
    {
        public double S0, S1;
        public V2 At;
        public double Angle;
    }

    /// <summary>A conduit end that reads live or dead: where sparks go (design §8.5).</summary>
    public sealed class CordEnd
    {
        internal V2 Tip;
        internal V2 Dir;
        internal Cell NetCell;
        public bool Wall;
    }

    public sealed class LaidPiece
    {
        public string Key;
        internal Cell Owner;
        public List<CordStrand> Strands = new List<CordStrand>();
        public List<CordDecal> Decals = new List<CordDecal>();
        public List<CordEnd> Ends = new List<CordEnd>();
        /// <summary>Net cells whose live flag this piece's LOOK or KEY depends on beyond its Ends (tangle and device-strip
        /// LEDs; a cord's wall terminal, ring seam and device stub ends): the component's live poll re-prints the piece when one flips.</summary>
        internal List<Cell> LiveKeys = new List<Cell>();
        public bool Unroutable;
        /// <summary>Barrier crossings the cord dives through (dive-through, owner 2026-10-06); 0 = an all-surface cord.</summary>
        public int Dives;
        public double PathLen, LaidRatio;
        /// <summary>Corridor rect and the walkability hash it was planned on (§8.2.7).</summary>
        public int CX0, CZ0, CX1, CZ1;
        public ulong CorridorHash;
        /// <summary>What LayEdge reads from the graph beyond the cache key: the parallel flag (a pair joined by
        /// more than one edge routes through its chain's middle cell) and the spur knots. A cached piece is reused
        /// only when this matches too (lane F 2026-10-02: a ring split by a connector kept its parallel route).</summary>
        public string LaySig;
        public string EndA, EndB;   // oracle-style "type:x,z"
        /// <summary>GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG: the cell box everything this piece draws or was planned on covers
        /// (corridor, owner, strand points, decals, end tips), filled once by CordReach.BoxOf; a reused piece keeps it.</summary>
        internal int[] ReachBox;
        /// <summary>GSS_SLICE_FIX_LONE_REBUILD_HITS_140MS: memos the component's rebuild tail fills once per piece object on the
        /// main thread after publish (RebuildTail): net tokens, and the key+geometry part of its section signature.</summary>
        internal string NetTokA, NetTokB;
        internal ulong SigMemo;
        internal bool SigMemoSet;
        /// <summary>Its first strand went through the short-lead vary passes (cords_never_repeat), so <see cref="CordBuilder"/>'s twin pass may draw it as
        /// one of its ~twin shapes; and that strand's <see cref="CordShape.Sample"/>, made once per piece object.</summary>
        internal bool Varied;
        internal double[] ShapeMemo;
        /// <summary>A varied first strand's ~twin shapes (entry t-1 from the "~twin" + t vary streams, null where that shape had more lay faults than the
        /// lead's own), drawn with the lead so the twin pass lays nothing; and the twin pieces made of them, once per piece object.</summary>
        internal List<V2>[] TwinPts;
        /// <summary>The tied loops of each <see cref="TwinPts"/> shape (null: the lead has none): its own list, laid with the shape. CordSlacken moves the list it is given by the
        /// length it adds, so a shape laid from the lead's un-varied cord carries its own copy, never the lead's (T_SLACK_TIES_STAY_ON_THE_CORD).</summary>
        internal List<CordTie>[] TwinTies;
        internal LaidPiece[] TwinAlts;

        /// <summary>This piece with its first strand drawn as <see cref="TwinPts"/>[<paramref name="ti"/>]: everything else shared, its own key, its memos unset.</summary>
        internal LaidPiece TwinOf(int ti)
        {
            var a = (LaidPiece)MemberwiseClone();
            a.Strands = new List<CordStrand>(Strands);
            a.Strands[0] = Strands[0].With(TwinPts[ti], TwinTies?[ti]);
            a.Key = Key + "~twin" + (ti + 1);
            a.SigMemoSet = false;
            a.SigMemo = 0;
            a.ReachBox = null;
            a.NetTokA = a.NetTokB = null;
            a.Varied = false;
            a.ShapeMemo = null;
            a.TwinPts = null;
            a.TwinTies = null;
            a.TwinAlts = null;
            return a;
        }

        public ulong GeometryHash()
        {
            ulong h = 1469598103934665603UL;
            foreach (CordStrand s in Strands)
                foreach (V2 p in s.Pts)
                {
                    h = (h ^ unchecked((ulong)(long)Math.Round(p.X * 1000))) * 1099511628211UL;
                    h = (h ^ unchecked((ulong)(long)Math.Round(p.Z * 1000))) * 1099511628211UL;
                }
            return h;
        }
    }

    public sealed class BuildOptions
    {
        internal LayParams Lay = new LayParams { FillFlats = true, SoftPins = true, RoundExcursions = true, RoundLoops = true, ShortBow = true, FairBends = true };
        public bool Tangles = true;
        public bool NeedlessLoops = true;
        public ulong Seed = 1;
        /// <summary>Messiness: dense fields of at least this many cells become a tangle (setting, 6-20).</summary>
        public int TangleMin = CordGraph.TangleMin;
        /// <summary>Strips (ExtensionCord) or junction boxes (every other style) in piles and at device stubs.</summary>
        public PileArt Pile = PileArt.Junctions;
        /// <summary>Per-build style stage 2: the pile art of the RUN at a cell (strips in a Modern run, junction boxes in every
        /// other), null where the cell stores no style (then <see cref="Pile"/>, the default look's).</summary>
        internal Func<Cell, PileArt?> PileAt;

        internal PileArt PileFor(Cell c) => PileAt?.Invoke(c) ?? Pile;
        /// <summary>Where the device plug of the default look ends (its Plug.png boot, plug widths behind the texture centre:
        /// <see cref="CordBuilder.PlugBootU"/>), and per cell where the run stores a look (null = the default).</summary>
        public double PlugBoot = CordBuilder.ExtPlugBootU;
        internal Func<Cell, double?> PlugBootAt;
        internal double PlugBootFor(Cell c) => PlugBootAt?.Invoke(c) ?? PlugBoot;
        /// <summary>Stage 2: each run's pile art and plug boot follow the look the run stores at a cell (strips in Modern,
        /// junction boxes otherwise; null = no stored look, the default's). The one recipe for every build of a map, the
        /// component's and every from-scratch build that is compared with it: a fresh build without it keyed every styled
        /// run by the default look and read a whole review station as diverged (RIMMANDRAKE_MEND_SLACK_STYLED_RUNS_FRESH_BUILD_DIVERGES).</summary>
        internal BuildOptions UseLooks(Func<Cell, string> lookAt)
        {
            PileAt = c => lookAt(c) is string l ? (l == "Modern" ? PileArt.Strips : PileArt.Junctions) : (PileArt?)null;
            PlugBootAt = c => lookAt(c) is string l ? CordBuilder.PlugBootU(l) : (double?)null;
            return this;
        }
        /// <summary>Dive-through (owner 2026-10-06: cords dive through walls and water; setting, default on): a lead with no
        /// walkable route dives at the barrier it meets and resurfaces beyond it, instead of being drawn unroutable.</summary>
        public bool DiveThrough = true;
        /// <summary>CORD_PLUG_FIX_FINDS_THE_PIPE_SLOT (owner 2026-10-23: "It should favor diagonal approaches sliding underneath,
        /// to avoid confusion."; setting, default on): a cord into a building comes in at a diagonal, off every cell-edge
        /// midpoint (where pipe and hose ports sit), and slides under the art to the centroid.</summary>
        public bool SlideUnder = true;
        /// <summary>Machines whose art draws a real power connector where the cord meets it (the tap clamp's jaws): they keep the
        /// straight, square plug under SlideUnder.</summary>
        public HashSet<string> StraightPlugIds = new HashSet<string>();
        /// <summary>GSS_PLAN_FIX_SECOND_PER_FULL_BUILD (live round 4: a planned build of 248 edges took ~1 s in one frame, 97%
        /// of it the per-strand settle): the ms one Build may run before it stops laying edges (counted from the Build's start,
        /// so the graph reduce and keys spend it too); 0 = unlimited (every selftest). Over budget
        /// (after at least one lay, so a run of Builds always converges) an edge shows its previous piece, or nothing, and
        /// counts in <see cref="CordBuilder.LastPending"/>; the next Build lays it. Each edge is laid alone and
        /// deterministically, so a run of budgeted Builds ends bit-identical to one unbudgeted Build.</summary>
        public double LayBudgetMs;
        /// <summary>GSS_SLICE_FIX_EDGE_OVERSHOOTS_BUDGET (live r3 2026-10-26: one LayEdge costs 6.3 ms mean, 28 ms max on Mono,
        /// so a budget checked between edges still held slices of 42 ms): the caller lays NO edge. A missed edge is laid on a
        /// worker thread (one batch per builder, the hose's HoseLayQueue pattern) against this Build's world and graph, which
        /// nothing writes after the Build; it shows its previous piece, or nothing, and counts in LastPending until a later
        /// Build takes the landed piece (checked against that Build's world exactly as a cache hit is). LayEdge is a pure
        /// function of its inputs, so a run of async Builds ends bit-identical to one unbudgeted Build. LayBudgetMs is not
        /// used for an async Build (except for an edge whose worker lay threw: that one lays on the caller and throws there).</summary>
        public bool AsyncLay;
    }

    /// <summary>
    /// Builds every cord piece of a map. Holds the per-edge cache: an edge whose endpoints, chain,
    /// live flags and corridor walkability are unchanged re-emits its cached polylines bit-identically
    /// and costs no planning (§8.2.7).
    /// </summary>
    public sealed class CordBuilder
    {
        private Dictionary<string, LaidPiece> cache = new Dictionary<string, LaidPiece>(), spareCache = new Dictionary<string, LaidPiece>();
        public int LastPlanned, LastReused;
        /// <summary>Edges the last Build left to a later Build because <see cref="BuildOptions.LayBudgetMs"/> ran out.</summary>
        public int LastPending;

        /// <summary>GSS_SLICE_FIX_EDGE_OVERSHOOTS_BUDGET (see <see cref="BuildOptions.AsyncLay"/>): edges the last Build took
        /// from the worker (counted in LastPlanned too); edges it laid on the caller (an async Build lays none); worker
        /// batches started; the last worker lay's exception text; isLive asks a worker lay made outside the two endpoints
        /// (answered false: must stay 0, SelfTest).</summary>
        public int LastLanded, LastLaidOnCaller, LayBatches;
        public string LastLayFault;
        /// <summary>Selftest seam only (never set by the game): called on the worker with the edge key before each lay, so a test can make a worker lay throw.</summary>
        internal Action<string> WorkerLayHook;
        /// <summary>Selftest seam only (never set by the game): called on the graph worker before each reduce.</summary>
        internal Action GraphJobHook;
        internal static int LiveMisses;

        private sealed class LayJob { public EdgePlan Ep; public string Fk; public bool LiveA, LiveB; }

        // under layLock: the worker's output and the keys still worth laying; the main thread owns inFlight and layFaulted
        private readonly object layLock = new object();
        private Dictionary<string, LaidPiece> landed = new Dictionary<string, LaidPiece>();
        private readonly Dictionary<string, string> layFaults = new Dictionary<string, string>();
        private HashSet<string> layWanted = new HashSet<string>();
        private bool layRunning;
        private readonly HashSet<string> inFlight = new HashSet<string>(), layFaulted = new HashSet<string>();

        /// <summary>A Build has something new to take, or nothing laying: the caller's next budgeted Build is worth running.
        /// While a graph job runs with nothing landed a Build could only show the last pieces again, so it is not.</summary>
        public bool LayReady
        {
            get
            {
                lock (layLock)
                {
                    if (graphLanded != null || graphFault != null) return true;
                    if (graphRunning) return false;
                    return landed.Count > 0 || !layRunning;
                }
            }
        }
        /// <summary>GSS round 9 (live round 8: 40-50 frame rebuilds a second while the worker landed pieces, each one a
        /// whole-map snapshot copy, a Build and the publish tail; the slowest slices were pauses no phase owned, so the
        /// lever is fewer slices, not a faster one). <see cref="LayReady"/> held until the landed pieces are worth a
        /// rebuild: a graph landed or faulted, the lay batch ended, at least <see cref="CoalescePieces"/> landed, or the
        /// oldest landed piece is <see cref="CoalesceMs"/> old (so a slow batch still shows within that). nowTs: Stopwatch
        /// ticks (a parameter so the SelfTest drives the clock).</summary>
        public bool LayReadyCoalesced(long nowTs)
        {
            lock (layLock)
            {
                if (graphLanded != null || graphFault != null) return true;
                if (graphRunning) return false;
                if (!layRunning) return true;
                if (landed.Count == 0) return false;
                if (landed.Count >= CoalescePieces) return true;
                return (nowTs - firstLandTs) * 1000.0 / System.Diagnostics.Stopwatch.Frequency >= CoalesceMs;
            }
        }
        public int CoalescePieces = 64;
        public double CoalesceMs = 100.0;
        /// <summary>Stopwatch ticks when the first piece of the current landed set landed (under layLock).</summary>
        private long firstLandTs;
        /// <summary>The lay worker is running a batch / the graph worker a job (the round 9 slice record's worker flags).</summary>
        public bool LayWorkerBusy { get { lock (layLock) return layRunning; } }
        public bool GraphWorkerBusy { get { lock (layLock) return graphRunning; } }
        /// <summary>A worker batch (lays or a graph job) is still running (SelfTest waits on it).</summary>
        public bool LayRunning { get { lock (layLock) return layRunning || graphRunning; } }

        /// <summary>GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS: the graph worker. One job at a time reduces a changed graph off the
        /// caller (CordGraph.Reduce, PlanEdges, the node order and junction decals: every whole-map step of a graph change) for
        /// the inputs of the Build that started it; a later Build adopts it only when its own inputs are equal, compared
        /// exactly. LastGraphPending: the last Build waited on it (showed the previous pieces). GraphJobs started, graphs
        /// adopted; the last job's exception text (after one, this builder reduces on the caller, where it throws).</summary>
        public bool LastGraphPending;
        public int GraphJobs, GraphLanded;
        public string LastGraphFault;

        private sealed class GraphJob
        {
            public InputBuf In;
            public CordGraph G;
            public List<EdgePlan> Plan;
            public List<KeyValuePair<VId, CordNode>> NodeOrder;
            public Dictionary<VId, LaidPiece> Junctions;
        }

        // under layLock: the worlds a running worker reads (the lay batch's Build world and its graph's world; the graph job's)
        private CordWorld layWorld, layGraphWorld, graphWorld;

        /// <summary>GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS round 10 (SnapshotPool): adds every world this builder may still read
        /// after its Build returned -- the current graph's, the plan's and junctions' graphs', a landed graph's, and a running
        /// lay batch's or graph job's -- so a pooled snapshot is never refilled under a reader. Null entries are skipped.</summary>
        internal void HeldWorlds(List<CordWorld> into)
        {
            void Add(CordWorld w) { if (w != null) into.Add(w); }
            Add(Graph?.World); Add(planFor?.World); Add(junctionsFor?.World);
            lock (layLock)
            {
                Add(graphLanded?.G?.World);
                if (graphRunning) Add(graphWorld);
                if (layRunning) { Add(layWorld); Add(layGraphWorld); }
            }
        }

        // under layLock: the graph worker's output, fault and running flag; graphFaulted is the caller's
        private GraphJob graphLanded;
        private string graphFault;
        private bool graphRunning, graphFaulted;
        private List<LaidPiece> lastOut = new List<LaidPiece>();

        /// <summary>GSS_PLAN_FIX_SECOND_PER_FULL_BUILD: a graph's exact inputs, the numbers and the machine ids and links, in
        /// buffers kept across Builds. A Build compares them, it does not keep them: on the live scene they cost 76 KB of frame
        /// allocation per hand-off (selftest AllocBudget), and an allocation that size on the frame pays Unity's incremental collector by its size
        /// (a 25.8 ms slice, 21.6 of it in the two allocating steps of a hand-off that usually costs under 0.3 ms).</summary>
        private sealed class InputBuf
        {
            public const int Floor = 16384;
            public readonly List<long> Nums = new List<long>(Floor);
            private char[] ids = new char[Floor];
            private int n;
            public int IdLength => n;
            public void Clear() { Nums.Clear(); n = 0; }
            public void Add(char c)
            {
                if (n == ids.Length) Array.Resize(ref ids, n * 2);
                ids[n++] = c;
            }
            public void Add(string t)
            {
                if (n + t.Length > ids.Length) Array.Resize(ref ids, Math.Max(n + t.Length, ids.Length * 2));
                t.CopyTo(0, ids, n, t.Length);
                n += t.Length;
            }
            public bool SameIds(InputBuf o)
            {
                if (n != o.n) return false;
                for (int i = 0; i < n; i++) if (ids[i] != o.ids[i]) return false;
                return true;
            }
            public void CopyFrom(InputBuf o)
            {
                Nums.Clear();
                Nums.AddRange(o.Nums);
                if (ids.Length < o.n) ids = new char[o.ids.Length];
                Array.Copy(o.ids, ids, o.n);
                n = o.n;
            }
        }
        /// <summary>Input buffers of finished graph jobs (caller only; a job holds at most one running and one landed).</summary>
        private readonly Stack<InputBuf> freeBufs = new Stack<InputBuf>();

        private void StartGraph(CordWorld w, BuildOptions opt, int tangleMin, int spurMax, InputBuf inputs)
        {
            lock (layLock)
            {
                if (graphRunning) return;
                graphRunning = true;
                graphWorld = w;
            }
            GraphJobs++;
            InputBuf held = freeBufs.Count > 0 ? freeBufs.Pop() : new InputBuf();
            held.CopyFrom(inputs);
            var job = new GraphJob { In = held };
            ulong seed = opt.Seed;
            bool slide = opt.SlideUnder;
            HashSet<string> plugs = opt.StraightPlugIds;
            System.Threading.ThreadPool.QueueUserWorkItem(_ =>
            {
                try
                {
                    GraphJobHook?.Invoke();
                    CordGraph g = CordGraph.Reduce(w, seed, tangleMin, spurMax, slide, plugs);
                    job.G = g;
                    job.Plan = PlanEdges(g);
                    job.NodeOrder = g.Nodes.OrderBy(k => k.Key).ToList();
                    job.Junctions = new Dictionary<VId, LaidPiece>();
                    foreach (var kv in job.NodeOrder)
                        if (kv.Value.Type == NodeType.Junction) job.Junctions[kv.Key] = JunctionPiece(g, kv.Key, kv.Value, seed);
                    lock (layLock) { graphLanded = job; graphRunning = false; graphWorld = null; }
                }
                catch (Exception ex)
                {
                    lock (layLock) { graphFault = ex.ToString(); graphRunning = false; graphWorld = null; }
                }
            });
        }

        /// <summary>A junction's decal piece: reads only the graph and the seed (round 2), so the caller and the graph worker
        /// make the same one.</summary>
        private static LaidPiece JunctionPiece(CordGraph g, VId v, CordNode nd, ulong seed)
        {
            var p = new LaidPiece { Key = "node:" + v, Owner = nd.Cell };
            JunctionPose jp = PoseJunction(g, v, seed);
            p.Decals.Add(new CordDecal(jp.Kind, jp.Centre, jp.Angle, JunctionScale) { Ports = jp.Ports });
            return p;
        }

        /// <summary>A Modern junction's long power strip, its LEDs reading the net. The key carries the LED state, so a flip repaints.</summary>
        private static LaidPiece StripPiece(CordGraph g, VId v, CordNode nd, ulong seed, bool lit)
        {
            var p = new LaidPiece { Key = "node:" + v + (lit ? ":lit" : ":dark"), Owner = nd.Cell };
            StripPose sp = PoseStrip(g, v, seed);
            p.Decals.Add(new CordDecal(lit ? DecalKind.PowerStrip : DecalKind.PowerStripDark, sp.Centre, sp.Angle, JunctionStripScale));
            p.LiveKeys.Add(nd.Cell);
            return p;
        }

        /// <summary>Publishes the keys this Build still misses (the worker skips any other) and, with no batch running, starts
        /// one on the thread pool for the queued edges. The world and graph are this Build's: the adapter snapshots a fresh
        /// world per rebuild and nothing writes it or a reduced graph afterwards, so the worker only reads them.</summary>
        private void StartLays(CordWorld w, CordGraph g, BuildOptions opt, HashSet<string> wantNow, List<LayJob> queue)
        {
            lock (layLock)
            {
                layWanted = wantNow;
                if (layRunning || queue.Count == 0) return;
                layRunning = true;
                layWorld = w; layGraphWorld = g.World;
            }
            foreach (LayJob j in queue) inFlight.Add(j.Fk);
            LayBatches++;
            System.Threading.ThreadPool.QueueUserWorkItem(_ => RunLays(w, g, opt, queue));
        }

        private void RunLays(CordWorld w, CordGraph g, BuildOptions opt, List<LayJob> jobs)
        {
            try
            {
                foreach (LayJob j in jobs)
                {
                    lock (layLock) if (!layWanted.Contains(j.Fk)) continue;
                    try
                    {
                        WorkerLayHook?.Invoke(j.Fk);
                        Cell ca = j.Ep.CellA, cb = j.Ep.CellB;
                        bool la = j.LiveA, lb = j.LiveB;
                        Func<Cell, bool> live = c =>
                        {
                            if (c == ca) return la;
                            if (c == cb) return lb;
                            System.Threading.Interlocked.Increment(ref LiveMisses);
                            return false;
                        };
                        LaidPiece lp = LayEdge(w, g, j.Ep.Edge, j.Ep.EKey, j.Ep.Parallel, opt, live);
                        WatchKeyCells(lp, j.Ep);
                        lp.Key = j.Fk;
                        lp.LaySig = j.Ep.Sig;
                        lp.CorridorHash = CorridorHash(w, lp);
                        lock (layLock)
                        {
                            if (landed.Count == 0) firstLandTs = System.Diagnostics.Stopwatch.GetTimestamp();
                            landed[j.Fk] = lp;
                        }
                    }
                    catch (Exception ex)
                    {
                        lock (layLock) layFaults[j.Fk] = ex.ToString();
                    }
                }
            }
            finally
            {
                lock (layLock) { layRunning = false; layWorld = layGraphWorld = null; }
            }
        }
        /// <summary>Heap pieces by <see cref="TangleKey"/>: the last Build's, and this one's.</summary>
        private Dictionary<string, LaidPiece> tangleCache = new Dictionary<string, LaidPiece>(), tangleNext = new Dictionary<string, LaidPiece>();

        /// <summary>All a heap's piece reads: its cells, the seed, its look and live flag, the lay options, and every cell two round it (walkable, door, cost, busy,
        /// furniture, conduit, machine), which its connectors and the ground its cables walk are made of.</summary>
        private static string TangleKey(CordWorld w, CordGraph g, VId v, CordNode nd, BuildOptions opt, Func<Cell, bool> isLive)
        {
            List<Cell> comp = nd.Cells;
            int x0 = int.MaxValue, z0 = int.MaxValue, x1 = int.MinValue, z1 = int.MinValue;
            ulong h = 1469598103934665603UL;
            foreach (Cell c in comp.OrderBy(c => c))
            {
                h = (h ^ (ulong)(uint)(c.X * 73856093 ^ c.Z * 19349663)) * 1099511628211UL;
                x0 = Math.Min(x0, c.X - 2); z0 = Math.Min(z0, c.Z - 2); x1 = Math.Max(x1, c.X + 2); z1 = Math.Max(z1, c.Z + 2);
            }
            var machine = new HashSet<Cell>();
            foreach (MachineInfo m in w.Machines)
                if (m.X0 <= x1 && m.X0 + m.W > x0 && m.Z0 <= z1 && m.Z0 + m.H > z0)
                    for (int x = m.X0; x < m.X0 + m.W; x++)
                        for (int z = m.Z0; z < m.Z0 + m.H; z++) machine.Add(new Cell(x, z));
            for (int x = x0; x <= x1; x++)
                for (int z = z0; z <= z1; z++)
                {
                    var c = new Cell(x, z);
                    h = (h ^ CellSig(w, c) ^ (w.IsConduit(c) ? 1UL << 60 : 0UL) ^ (machine.Contains(c) ? 1UL << 59 : 0UL)) * 1099511628211UL;
                }
            return nd.Cell + "|" + h + "|" + opt.Seed + "|" + opt.PileFor(nd.Cell) + "|" + (isLive(nd.Cell) ? 'L' : 'D') + "|" + (opt.Lay.FairBends ? 'F' : '-') + "|" + comp.Count
                + "|" + string.Join(";", IncidentEnds(g, v).Select(end => end.Key));      // (a box heap too: its boxes draw the arms arriving cords take)
        }

        /// <summary>The piece each edge (by endpoint key) last showed: what a deferred edge keeps showing.</summary>
        private Dictionary<string, LaidPiece> shown = new Dictionary<string, LaidPiece>(), shownNext = new Dictionary<string, LaidPiece>();
        public CordGraph Graph { get; private set; }

        /// <summary>GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG (live 2026-10-26: CordBuilder.Build 15.3 ms at E=206 with every edge
        /// reused; offline the graph reduce was about 70% of that). The graph is a pure function of the conduit cells, their
        /// buried kind, the machines and the reduce options (CordGraph reads nothing else of the world), so when those inputs
        /// are equal to the last Build's -- compared exactly, not hashed -- the last graph is reused instead of re-reduced.</summary>
        public bool LastGraphReused;
        public int GraphReuses;
        /// <summary>GSS_SNAPSHOT_MEASURE_REBUILD_PER_DIG round 2: the last Build's phase split in ms (graph inputs, reduce or
        /// reuse, edge keys + cache checks + lays, node pieces, reach), so the live probe names where a rebuild's time goes.</summary>
        public double PhInputsMs, PhReduceMs, PhEdgesMs, PhNodesMs, PhReachMs, PhKeyMs, PhCorridorMs;
        private static double Ms(long a, long b) => (b - a) * 1000.0 / System.Diagnostics.Stopwatch.Frequency;
        private InputBuf graphIn = new InputBuf(), graphInNext = new InputBuf();
        /// <summary>graphIn holds a Build's inputs a later Build may reuse (a LinkAllowed world's never match).</summary>
        private bool graphInComparable;

        /// <summary>Where a terrain or roof change could alter the next Build (see CordReach); null before the first Build.</summary>
        internal CordReach Reach { get; private set; }

        internal List<LaidPiece> Build(CordWorld w, BuildOptions opt, Func<Cell, bool> isLive)
        {
            int tangleMin = opt.Tangles ? opt.TangleMin : int.MaxValue, spurMax = opt.NeedlessLoops ? CordGraph.SpurMax : 0;
            long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
            GraphInputs(w, opt, tangleMin, spurMax, graphInNext);
            long t1 = System.Diagnostics.Stopwatch.GetTimestamp();
            CordGraph g;
            LastGraphPending = false;
            // a LinkAllowed callback (selftest bands only; the game adapter never sets one) is opaque: always re-reduce
            bool reuse = Graph != null && w.LinkAllowed == null && graphInComparable && graphIn.SameIds(graphInNext) && SameInputs(graphIn.Nums, graphInNext.Nums);
            GraphJob adopt = null, gotGraph;
            // every Build takes the graph worker's output (a job that no Build adopts is dropped, so LayReady goes quiet)
            lock (layLock)
            {
                gotGraph = graphLanded;
                graphLanded = null;
                if (graphFault != null) { LastGraphFault = graphFault; graphFault = null; graphFaulted = true; }
            }
            if (!reuse && opt.AsyncLay && w.LinkAllowed == null && !graphFaulted)
            {
                // GSS_BUILD_FIX_SLICE_GROWS_WITH_CORDS: a changed graph is reduced, planned and its junctions posed on a worker
                // (whole-map work: 142 of a 188 ms frame at 8 lattices offline). The frame takes a landed graph only when its
                // inputs equal this Build's exactly (then it is the graph this Build would reduce); otherwise it starts a job
                // for this Build's inputs and shows the last pieces, touching nothing else of the builder.
                if (gotGraph != null && gotGraph.In.SameIds(graphInNext) && SameInputs(gotGraph.In.Nums, graphInNext.Nums)) adopt = gotGraph;
                else if (!graphFaulted)
                {
                    if (gotGraph != null) freeBufs.Push(gotGraph.In);
                    gotGraph = null;
                    StartGraph(w, opt, tangleMin, spurMax, graphInNext);
                    LastGraphPending = true;
                    LastPlanned = LastReused = LastLanded = LastLaidOnCaller = 0;
                    LastPending = Math.Max(1, LastPending);
                    long tw = System.Diagnostics.Stopwatch.GetTimestamp();
                    PhInputsMs = Ms(t0, t1); PhReduceMs = Ms(t1, tw); PhEdgesMs = PhNodesMs = PhReachMs = PhKeyMs = PhCorridorMs = 0;
                    // the very list the last full Build returned (nothing writes a returned list): no copy on the frame
                    return lastOut;
                }
            }
            if (gotGraph != null) freeBufs.Push(gotGraph.In);
            if (reuse)
            {
                g = Graph;
                LastGraphReused = true;
                GraphReuses++;
            }
            else if (adopt != null)
            {
                LastReduceWhy = ReduceWhy(w) + " (worker)";
                g = adopt.G;
                plan = adopt.Plan; planFor = g;
                junctions = adopt.Junctions; nodeOrder = adopt.NodeOrder; junctionsFor = g; junctionSeed = opt.Seed;
                LastGraphReused = false;
                GraphLanded++;
            }
            else
            {
                LastReduceWhy = ReduceWhy(w);
                g = CordGraph.Reduce(w, opt.Seed, tangleMin, spurMax, opt.SlideUnder, opt.StraightPlugIds);
                LastGraphReused = false;
            }
            (graphIn, graphInNext) = (graphInNext, graphIn);
            graphInComparable = w.LinkAllowed == null;
            Graph = g;
            long t2 = System.Diagnostics.Stopwatch.GetTimestamp();
            // the last cache's dictionary, retired below, is this one (a whole-map dictionary per frame was the Build's largest block)
            Dictionary<string, LaidPiece> next = spareCache;
            next.Clear();
            // sized once: growing it by doubling allocated about twice its final size
            var outp = new List<LaidPiece>(lastOut.Count + 16);
            LastPlanned = LastReused = LastPending = LastLanded = LastLaidOnCaller = 0;
            shownNext.Clear();
            // the worker's landed pieces (taken whatever this Build's mode: a landed piece is exactly what the caller would lay)
            Dictionary<string, LaidPiece> took = null;
            lock (layLock)
            {
                if (landed.Count > 0) { took = landed; landed = new Dictionary<string, LaidPiece>(); }
                if (!layRunning) inFlight.Clear();
                foreach (var kv in layFaults) { layFaulted.Add(kv.Key); LastLayFault = kv.Value; }
                layFaults.Clear();
            }
            var wantNow = new HashSet<string>();
            var queue = new List<LayJob>();
            // the pieces laid or kept under this Build's key (a deferred edge's previous piece is not one): the twin pass's
            laidBy.Clear();
            long layUntil = opt.LayBudgetMs > 0 ? t0 + (long)(opt.LayBudgetMs * System.Diagnostics.Stopwatch.Frequency / 1000.0) : long.MaxValue;
            // GPT deep review 2026-10-22 #11: a diving piece's corridor is the whole map; hash it ONCE per Build, not once per
            // cached diving edge (D x map cells). The world is only read during a Build, so the memo is exact.
            ulong? wholeMapSig = null;
            ulong Corridor(LaidPiece p) =>
                p.CX0 == 0 && p.CZ0 == 0 && p.CX1 == w.Width - 1 && p.CZ1 == w.Height - 1
                    ? (wholeMapSig ??= CorridorHash(w, p)) : CorridorHash(w, p);
            // round 2 (live 13.4 ms all-reused on Mono): everything in an edge's cache key that comes from the graph alone (endpoint
            // key, chain, node look, homes, tangle cells, lay signature) is formatted once per graph, not once per Build: the
            // per-edge double/enum formatting was most of an all-reused Build. The key string is unchanged, char for char.
            if (!ReferenceEquals(planFor, g)) { plan = PlanEdges(g); planFor = g; }
            string fingerprint = opt.Lay.Fingerprint();
            string optTail = (opt.DiveThrough ? "V" : "") + (opt.SlideUnder ? "U" : "");
            long tKey = 0, tCorr = 0;
            foreach (EdgePlan ep in plan)
            {
                long k0 = System.Diagnostics.Stopwatch.GetTimestamp();
                CordEdge e = ep.Edge;
                bool parallel = ep.Parallel;
                string ekey = ep.EKey;
                string fk = ep.Key(isLive, fingerprint, PileBootTag(opt.PileFor(ep.CellA), opt.PlugBootFor(ep.CellA)),
                    PileBootTag(opt.PileFor(ep.CellB), opt.PlugBootFor(ep.CellB)), optTail, keyText);
                string sig = ep.Sig;
                long k1 = System.Diagnostics.Stopwatch.GetTimestamp();
                tKey += k1 - k0;
                bool hit = cache.TryGetValue(fk, out LaidPiece old) && old.LaySig == sig && Corridor(old) == old.CorridorHash;
                tCorr += System.Diagnostics.Stopwatch.GetTimestamp() - k1;
                if (hit)
                {
                    next[fk] = old;
                    laidBy.Add(old);
                    outp.Add(old);
                    shownNext[ekey] = old;
                    LastReused++;
                    continue;
                }
                if (took != null && took.TryGetValue(fk, out LaidPiece got) && got.LaySig == sig && Corridor(got) == got.CorridorHash)
                {
                    // laid by the worker under this very key against a world whose corridor still matches: a cache hit
                    next[fk] = got;
                    laidBy.Add(got);
                    outp.Add(got);
                    shownNext[ekey] = got;
                    LastPlanned++;
                    LastLanded++;
                    continue;
                }
                if (opt.AsyncLay && !layFaulted.Contains(fk))
                {
                    wantNow.Add(fk);
                    if (!inFlight.Contains(fk))
                        queue.Add(new LayJob { Ep = ep, Fk = fk, LiveA = isLive(ep.CellA), LiveB = isLive(ep.CellB) });
                    if (shown.TryGetValue(ekey, out LaidPiece prev)) { outp.Add(prev); shownNext[ekey] = prev; }
                    LastPending++;
                    continue;
                }
                if (LastLaidOnCaller > 0 && System.Diagnostics.Stopwatch.GetTimestamp() >= layUntil)
                {
                    // over the lay budget: keep showing this edge's previous piece (not cached under the new key) until a later Build
                    if (shown.TryGetValue(ekey, out LaidPiece prev)) { outp.Add(prev); shownNext[ekey] = prev; }
                    LastPending++;
                    continue;
                }
                LaidPiece lp = LayEdge(w, g, e, ekey, parallel, opt, isLive);
                WatchKeyCells(lp, ep);
                LastLaidOnCaller++;
                lp.Key = fk;
                lp.LaySig = sig;
                lp.CorridorHash = Corridor(lp);
                next[fk] = lp;
                laidBy.Add(lp);
                outp.Add(lp);
                shownNext[ekey] = lp;
                LastPlanned++;
            }
            // on a complete Build only: while edges are still pending a class is short of members, and the complete Build is what a cold one draws
            if (opt.Lay.FairBends && LastPending == 0)
            {
                if (twinDone && SameRefs(outp, twinIn))
                {
                    // every edge kept its piece: last Build's replacements, allocating nothing (an all-reused Build's 32 KB bound)
                    foreach (var kv in twinOut) outp[kv.Key] = kv.Value;
                    LastTwinRelays = twinOut.Count;
                }
                else
                {
                    twinIn.Clear();
                    twinIn.AddRange(outp);
                    twinOut.Clear();
                    PartTwins(opt, outp);
                    twinDone = true;
                    (twinMemo, twinNext) = (twinNext, twinMemo);
                    twinNext.Clear();
                }
            }
            else { LastTwinRelays = 0; twinDone = false; }
            (shown, shownNext) = (shownNext, shown);
            if (opt.AsyncLay) StartLays(w, g, opt, wantNow, queue);
            long t3 = System.Diagnostics.Stopwatch.GetTimestamp();
            if (!ReferenceEquals(junctionsFor, g) || junctionSeed != opt.Seed)
            {
                junctions = new Dictionary<VId, LaidPiece>();
                junctionsFor = g;
                junctionSeed = opt.Seed;
                nodeOrder = g.Nodes.OrderBy(k => k.Key).ToList();
            }
            if (!ReferenceEquals(stripsFor, g) || stripSeed != opt.Seed)
            {
                litStrips.Clear();
                darkStrips.Clear();
                stripsFor = g;
                stripSeed = opt.Seed;
            }
            // node pieces: junction decals (kept with the graph), tangles (cheap, never cached)
            foreach (var kv in nodeOrder)
            {
                CordNode nd = kv.Value;
                if (nd.Type == NodeType.Junction && opt.PileFor(nd.Cell) == PileArt.Strips)
                {
                    // d_modern_junction_strip: a Modern junction draws the long strip. Its look and LEDs can change on a kept
                    // graph, so both forms are kept with the graph and the cell's current look and net pick one
                    Dictionary<VId, LaidPiece> forms = isLive(nd.Cell) ? litStrips : darkStrips;
                    if (!forms.TryGetValue(kv.Key, out LaidPiece p)) forms[kv.Key] = p = StripPiece(g, kv.Key, nd, opt.Seed, ReferenceEquals(forms, litStrips));
                    outp.Add(p);
                }
                else if (nd.Type == NodeType.Junction)
                {
                    // a junction decal reads only the graph and the seed: kept with the graph (round 2)
                    if (!junctions.TryGetValue(kv.Key, out LaidPiece p)) junctions[kv.Key] = p = JunctionPiece(g, kv.Key, nd, opt.Seed);
                    outp.Add(p);
                }
                else if (nd.Type == NodeType.Tangle)
                {
                    // a heap's cables are walked out over its whole ground (pass 17: 16 ms a Build for the Scrapper colony's heap): kept while nothing in or round it changes
                    string tk = TangleKey(w, g, kv.Key, nd, opt, isLive);
                    if (!tangleCache.TryGetValue(tk, out LaidPiece tp)) tp = TanglePiece(w, g, kv.Key, nd, opt, isLive);
                    tangleNext[tk] = tp;
                    outp.Add(tp);
                }
            }
            // the spare cord of every needless spur: a loose loop out of an arm of its own on the box (CordGraph.SpurHanks: the box's pose reads
            // the same list). Where none fits it is not drawn. A power strip's needless spur is the socket left empty: no spare cord across its sockets
            int hankNo = 0;
            foreach (var sh in g.SpurHanks())
            {
                CordNode j = g.Nodes[sh.Key];
                var p = new LaidPiece { Key = "coil:" + sh.Key + ":" + hankNo++, Owner = j.Cell };
                if (opt.PileFor(j.Cell) != PileArt.Strips && sh.Value.Value.All(q => w.IsWalkable(q.Floor)))
                    p.Strands.Add(new CordStrand { Pts = sh.Value.Value, S0 = CordRng.Of(opt.Seed, "spurcoil", j.Cell.X, j.Cell.Z).Value(), Lay = "coil" });
                outp.Add(p);
            }
            (tangleCache, tangleNext) = (tangleNext, tangleCache);
            tangleNext.Clear();
            spareCache = cache;
            cache = next;
            lastOut = outp;
            long t4 = System.Diagnostics.Stopwatch.GetTimestamp();
            Reach = CordReach.Of(w, g, outp);
            long t5 = System.Diagnostics.Stopwatch.GetTimestamp();
            PhInputsMs = Ms(t0, t1); PhReduceMs = Ms(t1, t2); PhEdgesMs = Ms(t2, t3); PhNodesMs = Ms(t3, t4); PhReachMs = Ms(t4, t5); PhKeyMs = Ms(0, tKey); PhCorridorMs = Ms(0, tCorr);
            return outp;
        }

        /// <summary>Below this <see cref="CordShape.Distance"/> (cells) two cords of one length class are twins to the pass below: over the bar's 0.1 (the
        /// blind sweep reads its own 40-point frame), with margin.</summary>
        internal const double TwinApart = 0.15;
        /// <summary>The ~twin shapes a varied lead draws with its own, for the twin pass to choose among.</summary>
        internal const int TwinTries = 2;
        /// <summary>Pieces the last Build's twin pass drew as a ~twin shape (a probe count).</summary>
        public int LastTwinRelays;
        /// <summary>The twin pass's output per length class, memoised on the class's base pieces (by reference, in key order): the last Build's, and this one's.</summary>
        private Dictionary<string, (LaidPiece[] bases, LaidPiece[] outs)> twinMemo = new Dictionary<string, (LaidPiece[], LaidPiece[])>(),
                                                                          twinNext = new Dictionary<string, (LaidPiece[], LaidPiece[])>();

        /// <summary>The fast path's inputs (this Build's edge pieces before the pass) and the replacements the pass made, by index; the laid set.</summary>
        private readonly List<LaidPiece> twinIn = new List<LaidPiece>();
        private readonly List<KeyValuePair<int, LaidPiece>> twinOut = new List<KeyValuePair<int, LaidPiece>>();
        private readonly HashSet<LaidPiece> laidBy = new HashSet<LaidPiece>();
        private bool twinDone;

        private static bool SameRefs(IList<LaidPiece> a, IList<LaidPiece> b)
        {
            if (a.Count != b.Count) return false;
            for (int i = 0; i < a.Count; i++) if (!ReferenceEquals(a[i], b[i])) return false;
            return true;
        }

        /// <summary>A first strand's sample (made once per piece object) with its centroid and far-end x. The mean point gap is at least the gap between
        /// the two centroids over the same four ways, so a grid of settled centroids <see cref="TwinApart"/> wide finds every pair that could be twins.</summary>
        private sealed class TwinShape { public double[] S; public double Cx, Cz, Span; }
        private static TwinShape ShapeOf(LaidPiece p)
        {
            if (p.ShapeMemo == null) p.ShapeMemo = CordShape.Sample(p.Strands[0].Pts);
            double[] s = p.ShapeMemo;
            int n = s.Length / 2;
            double cx = 0, cz = 0;
            for (int i = 0; i < n; i++) { cx += s[2 * i]; cz += s[2 * i + 1]; }
            return new TwinShape { S = s, Cx = cx / n, Cz = Math.Abs(cz / n), Span = s[2 * (n - 1)] };
        }
        private sealed class TwinGrid
        {
            private readonly Dictionary<long, List<TwinShape>> cells = new Dictionary<long, List<TwinShape>>();
            private static long Cell(double x, double z) => ((long)Math.Floor(x / TwinApart) << 32) ^ (uint)(int)Math.Floor(z / TwinApart);
            private void Put(long k, TwinShape s) { if (!cells.TryGetValue(k, out var l)) cells[k] = l = new List<TwinShape>(); l.Add(s); }
            public void Add(TwinShape s)
            {
                long a = Cell(s.Cx, s.Cz), b = Cell(s.Span - s.Cx, s.Cz);
                Put(a, s);
                if (b != a) Put(b, s);
            }
            /// <summary>The smallest <see cref="CordShape.Distance"/> to a settled shape, under <see cref="TwinApart"/>; else MaxValue.</summary>
            public double Nearest(TwinShape s)
            {
                double m = double.MaxValue;
                int ix = (int)Math.Floor(s.Cx / TwinApart), iz = (int)Math.Floor(s.Cz / TwinApart);
                for (int dx = -1; dx <= 1; dx++)
                    for (int dz = -1; dz <= 1; dz++)
                        if (cells.TryGetValue(((long)(ix + dx) << 32) ^ (uint)(iz + dz), out var l))
                            foreach (TwinShape o in l)
                            {
                                double d = CordShape.Distance(s.S, o.S);
                                if (d < TwinApart) m = Math.Min(m, d);
                            }
                return m;
            }
        }

        /// <summary>
        /// cords_never_repeat across pieces (blind cycle 1, walled_residue: equal short leads side by side still twinned in 6 of 33600 pairs, each lead's vary
        /// shape drawn from its own key's stream, blind to its neighbours). Per length class (<see cref="CordShape.Table"/>'s), the leads that were not varied
        /// settle first, then each varied lead in key order: one under <see cref="TwinApart"/> of a settled lead takes the first of its ~twin shapes
        /// (<see cref="LaidPiece.TwinPts"/>, drawn with the lead, no more lay faults than its own) that parts from them all, else the farthest. The pass
        /// lays nothing and reads only the base pieces, so a pair that parts gets its base lay back and a complete incremental Build equals a cold one; the
        /// twin piece carries its own key (base key + "~twin" + t, after the '#', so the mix colour holds) and is a new piece object, so a section's key and
        /// geometry signature re-prints it. The cache keeps the base.
        /// </summary>
        private void PartTwins(BuildOptions opt, List<LaidPiece> outp)
        {
            LastTwinRelays = 0;
            var byClass = new SortedDictionary<int, List<int>>();
            for (int i = 0; i < outp.Count; i++)
            {
                LaidPiece p = outp[i];
                if (p.EndA == null || p.Strands.Count == 0 || !laidBy.Contains(p)) continue;
                List<V2> pts = p.Strands[0].Pts;
                if (pts == null || pts.Count < 4 || p.PathLen < 2) continue;
                int k = (int)Math.Round(p.PathLen / CordShape.ClassWidth) * CordShape.ClassWidth;
                if (!byClass.TryGetValue(k, out List<int> l)) byClass[k] = l = new List<int>();
                l.Add(i);
            }
            foreach (var kv in byClass)
            {
                List<int> ix = kv.Value;
                if (ix.Count < 2 || !ix.Any(i => outp[i].Varied)) continue;
                ix.Sort((a, b) => string.CompareOrdinal(outp[a].Key, outp[b].Key));
                LaidPiece[] bases = ix.Select(i => outp[i]).ToArray();
                string mk = opt.Seed + "|" + kv.Key + "|" + string.Join("\n", bases.Select(p => p.Key));
                if (!twinMemo.TryGetValue(mk, out var memo) || !SameRefs(memo.bases, bases))
                {
                    var outs = (LaidPiece[])bases.Clone();
                    var settled = new TwinGrid();
                    foreach (LaidPiece p in bases) if (!p.Varied) settled.Add(ShapeOf(p));
                    for (int k = 0; k < bases.Length; k++)
                    {
                        LaidPiece b = bases[k];
                        if (!b.Varied) continue;
                        TwinShape bs = ShapeOf(b);
                        double bestD = settled.Nearest(bs);
                        int bestT = -1;
                        TwinShape bestS = bs;
                        for (int ti = 0; ti < TwinTries && bestD < TwinApart && b.TwinPts != null; ti++)
                        {
                            if (b.TwinPts[ti] == null) continue;
                            b.TwinAlts ??= new LaidPiece[TwinTries];
                            LaidPiece alt = b.TwinAlts[ti] ??= b.TwinOf(ti);
                            TwinShape s = ShapeOf(alt);
                            double d = settled.Nearest(s);
                            if (d > bestD) { bestD = d; bestT = ti; bestS = s; }
                        }
                        settled.Add(bestS);
                        if (bestT >= 0) outs[k] = b.TwinAlts[bestT];
                    }
                    memo = (bases, outs);
                }
                twinNext[mk] = memo;
                for (int k = 0; k < ix.Count; k++)
                    if (!ReferenceEquals(memo.outs[k], bases[k])) { outp[ix[k]] = memo.outs[k]; twinOut.Add(new KeyValuePair<int, LaidPiece>(ix[k], memo.outs[k])); LastTwinRelays++; }
            }
        }

        /// <summary>One cord edge's graph-only key parts (round 2): PartA + live flags + PartB + options = the cache key.</summary>
        private sealed class EdgePlan
        {
            public CordEdge Edge;
            public string EKey, PartA, PartB, Sig;
            public bool Parallel;
            public Cell[] LiveCells;
            public bool[] LiveSeam;
            public Cell CellA, CellB;
            // GSS_PLAN_FIX_SECOND_PER_FULL_BUILD: the key this edge last made and what it was made of. An all-reused Build formatted
            // a fresh key per edge, most of the 625 KB it allocated per frame at E=980; an unchanged edge now returns the same
            // string. Caller only (the worker reads the fields above and a job's own Fk).
            private string memoKey, memoFingerprint, memoPileA, memoPileB, memoTail;
            private bool[] memoLive;

            public string Key(Func<Cell, bool> isLive, string fingerprint, string pileA, string pileB, string tail, StringBuilder text)
            {
                bool same = memoKey != null && memoFingerprint == fingerprint && memoPileA == pileA && memoPileB == pileB && memoTail == tail;
                memoLive ??= new bool[LiveCells.Length];
                for (int i = 0; i < LiveCells.Length; i++)
                {
                    bool l = isLive(LiveCells[i]);
                    if (memoLive[i] != l) { memoLive[i] = l; same = false; }
                }
                if (same) return memoKey;
                text.Clear().Append(PartA);
                for (int i = 0; i < LiveCells.Length; i++)
                    text.Append(memoLive[i] ? 'L' : 'D').Append(LiveSeam[i] ? "S" : "");
                text.Append(PartB).Append('#').Append(fingerprint).Append('#').Append(pileA).Append(pileB).Append(tail);
                memoFingerprint = fingerprint; memoPileA = pileA; memoPileB = pileB; memoTail = tail;
                return memoKey = text.ToString();
            }
        }

        /// <summary>The poll watches every cell whose live letter is in this piece's key (RIMMANDRAKE_HUNT_CORD_BUILDER_FRESH_DIFFERS_ONE_EDGE_OFFLINE).
        /// The key reads live/dead at each wall terminal, ring seam and device stub end (<see cref="PlanEdges"/>), but the lay drew
        /// no end there and listed no LiveKey, so the component's PollLive never saw that cell flip: after a battery charged, the
        /// running cord kept its dead key until an unrelated rebuild, and a fresh build read it live (D2_fresh_builder_same on
        /// F51_T12_S3, 2 of 3 runs on ArchSmall 2026-12-10).</summary>
        private static void WatchKeyCells(LaidPiece lp, EdgePlan ep)
        {
            foreach (Cell c in ep.LiveCells)
                if (!lp.LiveKeys.Contains(c) && !lp.Ends.Any(x => x.NetCell == c)) lp.LiveKeys.Add(c);
        }

        private List<EdgePlan> plan = new List<EdgePlan>();
        private readonly StringBuilder keyText = new StringBuilder();
        private CordGraph planFor, junctionsFor;
        private ulong junctionSeed;
        private Dictionary<VId, LaidPiece> junctions = new Dictionary<VId, LaidPiece>();
        private readonly Dictionary<VId, LaidPiece> litStrips = new Dictionary<VId, LaidPiece>(), darkStrips = new Dictionary<VId, LaidPiece>();
        private CordGraph stripsFor;
        private ulong stripSeed;
        private List<KeyValuePair<VId, CordNode>> nodeOrder = new List<KeyValuePair<VId, CordNode>>();

        private static string PileName(PileArt p) => p == PileArt.Strips ? "Strips" : p == PileArt.Junctions ? "Junctions" : p.ToString();

        /// <summary>The per-edge key parts, formatted exactly as the pre-round-2 per-Build loop did.</summary>
        private static List<EdgePlan> PlanEdges(CordGraph g)
        {
            var res = new List<EdgePlan>();
            var inv = System.Globalization.CultureInfo.InvariantCulture;
            List<CordEdge> cordEdges = g.CordEdges().ToList();
            var pairTotal = new Dictionary<string, int>();
            foreach (CordEdge x in cordEdges)
            {
                string k = PairKey(x.A, x.B);
                pairTotal.TryGetValue(k, out int tot);
                pairTotal[k] = tot + 1;
            }
            var pairCount = new Dictionary<string, int>();
            foreach (CordEdge e in cordEdges)
            {
                string pk = PairKey(e.A, e.B);
                pairCount.TryGetValue(pk, out int mult);
                pairCount[pk] = mult + 1;
                bool parallel = pairTotal[pk] > 1 || e.A == e.B;
                string ekey = EdgeKey(g, e, mult);
                var full = new StringBuilder(ekey).Append('#');
                foreach (VId v in e.Chain()) full.Append(v.ToString()).Append(';');
                foreach (VId v in new[] { e.A, e.B })
                {
                    // everything LayEdge/EndDecor read off the node beyond its type: whether a buried run ends inside the wall (a
                    // wall terminal), the open side of a dead end, the stub's direction and face. Without these a conduit removed
                    // behind a stub left its cached piece standing in the old look (gss fuzz seed 81: incremental != fresh).
                    CordNode nn = g.Nodes[v];
                    full.Append(nn.Type).Append(nn.WallTerminal ? "W" : "").Append(nn.Gap ? "G" : "")
                        .Append(nn.Cls).Append(nn.Out.X).Append('/').Append(nn.Out.Z)
                        .Append(nn.Into.X.ToString("0.00", inv)).Append('/').Append(nn.Into.Z.ToString("0.00", inv))
                        .Append(nn.Face.X.ToString("0.00", inv)).Append('/').Append(nn.Face.Z.ToString("0.00", inv))
                        .Append(nn.Under > 0 ? "U" + nn.Under.ToString("0.0", inv) : "").Append(',');
                    if (nn.Type == NodeType.Junction)
                    {
                        // A distant supply edit can turn this strip without changing this edge's chain.
                        full.Append('P');
                        HashSet<Cell> arms = g.ArmsOf(v), walls = g.WallArmsOf(v);
                        foreach (Cell d in Cell.Dirs4)
                            full.Append(arms.Contains(d) ? '1' : '0').Append(walls.Contains(d) ? 'W' : '-');
                        CordEdge upstream = g.StripLeadOf(v);
                        if (upstream != null)
                        {
                            V2 d = ArmDir(g, upstream, upstream.A == v);
                            full.Append(d.X).Append('/').Append(d.Z);
                        }
                        full.Append(';');
                        // Socket allocation depends on every incident graph end and which edge owns
                        // the captive lead, even when a different lead takes the same cardinal arm.
                        foreach (var end in IncidentEnds(g, v))
                            full.Append(end.Key).Append(ReferenceEquals(end.Edge, upstream) ? 'L' : '-').Append(';');
                    }
                    if (nn.Type == NodeType.Tangle)
                    {
                        // Incoming pile sockets are allocated across all incident ends.
                        full.Append('P');
                        foreach (var end in IncidentEnds(g, v)) full.Append(end.Key).Append(';');
                    }
                }
                var liveCells = new List<Cell>();
                var liveSeam = new List<bool>();
                foreach (VId v in new[] { e.A, e.B })
                    if (g.Nodes[v].Type == NodeType.Terminal || g.Nodes[v].WallTerminal || g.Nodes[v].Type == NodeType.StubDevice)
                    {
                        liveCells.Add(g.Nodes[v].Cell);
                        liveSeam.Add(g.Nodes[v].Seam);
                    }
                // GSS pre-release A7: IntoArt runs a wall device's lead on to its HOME (the wall it hangs on), so the home is
                // part of the key: a re-hung device used to keep a lead ending under its old wall
                var partB = new StringBuilder();
                foreach (VId v in new[] { e.A, e.B })
                {
                    MachineInfo hm = g.Nodes[v].IsMachine ? g.Nodes[v].Machine : null;
                    if (hm != null && hm.HasHome) partB.Append('H').Append(hm.HomeX).Append(',').Append(hm.HomeZ);
                    if (hm != null && hm.Foot) partB.Append('F');
                    if (hm != null) partB.Append('B').Append(BitConverter.DoubleToInt64Bits(hm.BaseDz)).Append(';');
                }
                foreach (VId v in new[] { e.A, e.B })
                    if (g.Nodes[v].Type == NodeType.Tangle && g.Nodes[v].Cells != null)
                    {
                        partB.Append("T").Append(g.Nodes[v].Cells.Count);   // round 5: the entry port follows the pile's connectors
                        foreach (Cell c in g.Nodes[v].Cells) partB.Append(';').Append(c.X).Append(',').Append(c.Z);

                    }
                // the boxes, cut ends and plates round it: a cord laid again keeps off them (OtherBoxes), so one appearing re-lays it
                full.Append('N');
                foreach (KeyValuePair<VId, CordNode> kv in NearNodes(g, e))
                    full.Append(kv.Key.ToString()).Append(kv.Value.Type).Append(kv.Value.Pos.X.ToString("0.00", inv)).Append('/').Append(kv.Value.Pos.Z.ToString("0.00", inv)).Append(';');
                res.Add(new EdgePlan
                {
                    Edge = e, EKey = ekey, PartA = full.ToString(), PartB = partB.ToString(), Sig = LaySignature(e, parallel),
                    Parallel = parallel, LiveCells = liveCells.ToArray(), LiveSeam = liveSeam.ToArray(),
                    CellA = g.Nodes[e.A].Cell, CellB = g.Nodes[e.B].Cell
                });
            }
            return res;
        }

        /// <summary>Inputs that determine CordGraph.Reduce: map size, reduce options, conduit cells and their buried kinds,
        /// ground around buried hookups, machine fields, and terrain-dependent machine plug positions.</summary>
        private static void GraphInputs(CordWorld w, BuildOptions opt, int tangleMin, int spurMax, InputBuf into)
        {
            into.Clear();
            List<long> nums = into.Nums;
            nums.Add(w.Width); nums.Add(w.Height);
            nums.Add(unchecked((long)opt.Seed)); nums.Add(tangleMin); nums.Add(spurMax); nums.Add(opt.SlideUnder ? 1 : 0);
            foreach (Cell c in w.ConduitCells())
            {
                nums.Add(((long)c.X << 32) | ((long)(uint)c.Z << 8) | (long)(byte)w.BuriedKind(c));
                // a needless spur's spare loop (CordGraph.SpurHanks) lies on the ground round its junction, and the box's pose reads whether it
                // fits: the ground round every conduit dead end (a spur's tip is one, its junction within spurMax cells, the loop within two
                // more) is the graph's input, so a wall or table set down there reduces the graph again
                if (HookupPick.Degree(w, c) != 1) continue;
                long ground = 17;
                int reach = spurMax + 3;
                for (int dx = -reach; dx <= reach; dx++)
                    for (int dz = -reach; dz <= reach; dz++)
                    {
                        var q = new Cell(c.X + dx, c.Z + dz);
                        ground = unchecked(ground * 1000003 + (!w.InBounds(q) ? 0 : (w.IsWalkable(q) ? 1 : 0) | (w.IsFurniture(q) ? 2 : 0) | (w.IsDoor(q) ? 4 : 0)));
                    }
                nums.Add(ground);
            }
            if (opt.StraightPlugIds != null && opt.StraightPlugIds.Count > 0)
            {
                var ids = opt.StraightPlugIds.ToList();
                ids.Sort(string.CompareOrdinal);
                foreach (string id in ids) { into.Add(id); into.Add('\u0001'); }
            }
            into.Add('\u0002');
            // round 2: the machines' numbers go into the exact long list (no per-Build double/int formatting); the ids and links
            // go to the id buffer. -1 separates the machines' variable-length hookup lists.
            foreach (MachineInfo m in w.Machines)
            {
                into.Add(m.Id); into.Add('\u0001');
                foreach (string l in m.MachineLinks) { into.Add(l); into.Add('\u0001'); }
                into.Add('\u0002');
                nums.Add(-1L); nums.Add((long)m.Kind); nums.Add(m.X0); nums.Add(m.Z0); nums.Add(m.W); nums.Add(m.H);
                nums.Add(m.Hookups.Count);
                foreach (Cell h in m.Hookups)
                {
                    nums.Add(((long)h.X << 32) | (uint)h.Z);
                    if (!w.IsBuried(h)) continue;
                    // CordGraph.FaceFor reads the ground around a buried hookup for the face its cord comes out of
                    long around = 0;
                    for (int dz = -3; dz <= 3; dz++)
                        for (int dx = -3; dx <= 3; dx++)
                            around = (around << 1) | (w.IsBuried(new Cell(h.X + dx, h.Z + dz)) ? 1L : 0L);
                    nums.Add(around);
                }
                nums.Add(BitConverter.DoubleToInt64Bits(m.InsetS)); nums.Add(BitConverter.DoubleToInt64Bits(m.InsetN));
                nums.Add(BitConverter.DoubleToInt64Bits(m.InsetE)); nums.Add(BitConverter.DoubleToInt64Bits(m.InsetW));
                nums.Add(BitConverter.DoubleToInt64Bits(m.BaseDz));
                if (m.HasHome) { nums.Add(1); nums.Add(m.HomeX); nums.Add(m.HomeZ); } else nums.Add(0);
                nums.Add(m.Foot ? 1 : 0);
                nums.Add(m.SidePorts ? 1 : 0);
                // MachinePlugPoint reads terrain outside the conduit cells. Record its selected positions so a wall
                // built or removed beside a machine cannot reuse a graph with the previous approach.
                bool slides = CordGraph.SlidesBy(opt.SlideUnder, m, opt.StraightPlugIds);
                bool corners = CordEntry.AtCorners(m.DefName);
                nums.Add(corners ? 1 : 0);
                for (int hi = 0; hi < Math.Max(1, m.Hookups.Count); hi++)
                {
                    Cell h = m.Hookups.Count == 0 ? new Cell(m.X0, m.Z0) : m.Hookups[hi];
                    V2 p = CordGraph.MachinePlugPoint(w, m, h, slides);
                    nums.Add(BitConverter.DoubleToInt64Bits(p.X));
                    nums.Add(BitConverter.DoubleToInt64Bits(p.Z));
                }
                // a corner-entry device's leads from a run under it start in the open conduit cells round its footprint
                // (CordGraph.CornerUnder): their plug points read the ground there too
                if (corners)
                    for (int x = m.X0 - 1; x <= m.X0 + m.W; x++)
                        for (int z = m.Z0 - 1; z <= m.Z0 + m.H; z++)
                        {
                            var c = new Cell(x, z);
                            if (m.Contains(c) || !w.IsConduit(c) || w.IsBuried(c)) continue;
                            V2 p = CordGraph.MachinePlugPoint(w, m, c, slides);
                            nums.Add(BitConverter.DoubleToInt64Bits(p.X));
                            nums.Add(BitConverter.DoubleToInt64Bits(p.Z));
                        }
            }
        }

        /// <summary>Why the last re-reduce could not reuse the graph (round 2: the live probe names what a far dig changed).</summary>
        public string LastReduceWhy = "";

        private string ReduceWhy(CordWorld w)
        {
            if (Graph == null) return "first";
            if (w.LinkAllowed != null) return "linkAllowed";
            if (!graphInComparable || !graphIn.SameIds(graphInNext)) return "machine ids/links";
            List<long> was = graphIn.Nums, now = graphInNext.Nums;
            int n = Math.Min(was.Count, now.Count), i = 0;
            while (i < n && was[i] == now[i]) i++;
            if (i < 6) return "size/options";
            int sep = now.IndexOf(-1L);
            string part = sep < 0 || i < sep ? "conduit cells" : "machine numbers";
            return part + " @" + i + " (" + was.Count + "->" + now.Count + ")";
        }

        private static bool SameInputs(List<long> a, List<long> b)
        {
            if (a.Count != b.Count) return false;
            for (int i = 0; i < a.Count; i++) if (a[i] != b[i]) return false;
            return true;
        }

        /// <summary>Everything LayEdge takes from the graph that the cache key (endpoints, chain, live flags, lay
        /// fingerprint) does not already pin: the parallel flag and the knot points.</summary>
        private static string LaySignature(CordEdge e, bool parallel)
        {
            var sb = new StringBuilder(parallel ? "P" : "S");
            foreach (V2 k in e.Knots)
                sb.Append(';').Append(k.X.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture))
                  .Append(',').Append(k.Z.ToString("0.000", System.Globalization.CultureInfo.InvariantCulture));
            return sb.ToString();
        }

        private static string PairKey(VId a, VId b) => a.CompareTo(b) <= 0 ? a + "|" + b : b + "|" + a;

        private sealed class IncidentIndex
        {
            public readonly Dictionary<VId, List<(CordEdge Edge, bool AtA, string Key)>> Ends =
                new Dictionary<VId, List<(CordEdge Edge, bool AtA, string Key)>>();
        }

        private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<CordGraph, IncidentIndex> incidentIndexes =
            new System.Runtime.CompilerServices.ConditionalWeakTable<CordGraph, IncidentIndex>();
        private static readonly List<(CordEdge Edge, bool AtA, string Key)> noIncidentEnds =
            new List<(CordEdge Edge, bool AtA, string Key)>();

        // Called by the graph constructor, before any frame or lay worker can read it.
        internal static void PrepareIncidentIndex(CordGraph g) { IncidentEnds(g, default(VId)); }

        /// <summary>Every graph cord end at a node, including both ends of a self-loop, in stable order.
        /// Indexed once per immutable graph so fitting allocation never scans the whole graph per end.</summary>
        private static List<(CordEdge Edge, bool AtA, string Key)> IncidentEnds(CordGraph g, VId v)
        {
            IncidentIndex index = incidentIndexes.GetValue(g, graph =>
            {
                var result = new IncidentIndex();
                var counts = new Dictionary<string, int>();
                foreach (CordEdge edge in graph.CordEdges())
                {
                    string pair = PairKey(edge.A, edge.B);
                    counts.TryGetValue(pair, out int mult);
                    counts[pair] = mult + 1;
                    string key = EdgeKey(graph, edge, mult);
                    void Add(VId node, bool atA)
                    {
                        if (!result.Ends.TryGetValue(node, out var list))
                            result.Ends[node] = list = new List<(CordEdge Edge, bool AtA, string Key)>();
                        list.Add((edge, atA, key + (atA ? ":A" : ":B")));
                    }
                    Add(edge.A, true);
                    Add(edge.B, false);
                }
                foreach (var list in result.Ends.Values)
                    list.Sort((a, b) => StringComparer.Ordinal.Compare(a.Key, b.Key));
                return result;
            });
            return index.Ends.TryGetValue(v, out var ends) ? ends : noIncidentEnds;
        }

        /// <summary>Seed from the two endpoint cells, their node types and positions, plus the index
        /// among parallel edges: an unrelated edit never reshuffles a cord (§8.2.5).</summary>
        public static string EdgeKey(CordGraph g, CordEdge e, int mult)
        {
            string Ka(VId v, V2 p) => v.T + ":" + g.Nodes[v].Cell.X + "," + g.Nodes[v].Cell.Z + ":" +
                                     p.X.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture) + "," +
                                     p.Z.ToString("0.00", System.Globalization.CultureInfo.InvariantCulture);
            string a = Ka(e.A, e.PA), b = Ka(e.B, e.PB);
            return (string.CompareOrdinal(a, b) <= 0 ? a + "|" + b : b + "|" + a) + "|" + mult;
        }

        private static ulong CorridorHash(CordWorld w, LaidPiece p)
        {
            ulong h = 1469598103934665603UL;
            for (int z = p.CZ0; z <= p.CZ1; z++)
                for (int x = p.CX0; x <= p.CX1; x++)
                {
                    var c = new Cell(x, z);
                    h = (h ^ CellSig(w, c)) * 1099511628211UL;
                }
            return h;
        }

        /// <summary>One cell's part of a corridor hash: walkable, door, and (GPT source read 2026-10-06 B7/A13) the route cost
        /// (trees 1.5, water 3), so a tree cut or planted re-plans the cords and hoses through it instead of leaving the old
        /// route standing until a reload. CORD_LOOP_UNTANGLE_LASSOED_A_PIPE: a busy cell (a pipe or conduit laid there) is folded
        /// in too, so building a pipe beside a cord re-lays the loops that would now lasso it (the hose world has no busy
        /// cells, so its shared CordSig.CellSig formula is untouched).</summary>
        internal static ulong CellSig(CordWorld w, Cell c) => CordSig.CellSig(w, c) ^ (w.IsBusy(c) ? 1UL << 62 : 0UL) ^ (w.IsFurniture(c) ? 1UL << 61 : 0UL);

        /// <summary>An edge with a machine at either end is that device's lead: one cord (round 3).</summary>
        /// <summary>The edge's conduit line: the polyline through its chain's conduit cell centres (cords_lie_slack's "off the conduit line").</summary>
        internal static List<V2> ConduitLine(CordEdge e)
        {
            var o = new List<V2>();
            foreach (VId v in e.Chain()) if (v.T == 'c' || v.T == 'w') o.Add(v.A.Centre);
            return o.Count >= 2 ? o : null;
        }


        /// <summary>An end whose fitting faces one fixed way and may be left from its very tip (a junction arm, a stub's plate, a pile port): never a cut end
        /// (its live run and limp curl are authored) or a machine's plug (the plug is placed with its own approach).</summary>
        private static bool FittedTip(CordNode nd, BuildOptions opt) => !nd.IsMachine && opt.PileFor(nd.Cell) != PileArt.Strips
            && (nd.Type == NodeType.Junction || nd.Type == NodeType.Tangle || nd.Type.ToString().StartsWith("Stub", StringComparison.Ordinal));

        /// <summary>The cord at an end the cut-lead passes (Fair, Slacken) leave as laid: a cut end's whole live run, limp curl and writhing tail
        /// (<see cref="CutKeep"/>: the live end's art reads 0.6 cell of it straight, and the bend bar reads a cut end's first cell as its own, LimpReach), else <see cref="FairPin"/>.</summary>
        private static double CutPin(CordNode nd, Func<Cell, bool> isLive) => nd.Type == NodeType.Terminal && !nd.Seam ? CutKeep : FairPin(nd, isLive);
        private const double CutKeep = 1.0;

        /// <summary>A faired cut lead's join: <see cref="CordShape.Fair"/> leaves the cut end's kept run (<see cref="CutKeep"/>) as laid and draws the cord after it in,
        /// so the two can meet at an angle the fold check refuses, and the fairing was dropped, its bends with it (blind cycle 1's last 4 bends). The cord from the kept
        /// run's end on to <see cref="BlendReach"/> further is laid again as a Dubins path leaving the kept run's own heading, no tighter than <see cref="BlendRadii"/>
        /// (82 degrees a cell at 0.7: under the bar's 90), into the faired cord's own heading there. Geometry first: cut_end_sweep.py (cycle_1/lane2/judge_the_judge)
        /// finds such a lay, with slack, stray and two distinct shapes, in every chord x kept-run heading x fitting cell. -> null when no join is clear and fold-free.</summary>
        private static List<V2> BlendCutRun(CordWorld w, List<V2> laid, List<V2> P, bool atStart, LaidPiece piece, double keep)
        {
            if (P == null || P.Count < 8 || laid == null || laid.Count < 4) return null;
            // the kept run as laid, from the cord before the fairing: the fairing's own resample bends its last sample toward the drawn-in cord
            List<V2> O = atStart ? new List<V2>(laid) : Enumerable.Reverse(laid).ToList();
            double[] co = Geo.CumLen(O);
            if (co[co.Length - 1] < keep + 1.0) return null;
            var kept = new List<V2>();
            for (int k = 0; k < O.Count && co[k] < keep; k++) kept.Add(O[k]);
            V2 a = PointAlong(O, co, keep), ta = a - PointAlong(O, co, keep - 0.15);
            if (ta.Len < 1e-9 || kept.Count < 2) return null;
            List<V2> Q = atStart ? new List<V2>(P) : Enumerable.Reverse(P).ToList();
            double[] cum = Geo.CumLen(Q);
            double L = cum[cum.Length - 1];
            int k0 = Array.BinarySearch(cum, keep);
            if (k0 < 0) k0 = ~k0;
            if (k0 < 2 || k0 > Q.Count - 4) return null;
            double ha = Math.Atan2(ta.Z, ta.X);
            int kinks = CordShape.Kinks(P).Count, bad = CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, P);
            List<MachineInfo> own = CordShapeAudit.OwnMachines(w, piece.EndA, piece.EndB);
            var why = HopWhy == null ? null : new Dictionary<string, int>();
            void No(string x) { if (why != null) why[x] = why.TryGetValue(x, out int k) ? k + 1 : 1; }
            bool Clear(V2 q)
            {
                Cell c = q.Floor;
                if (!w.IsWalkable(c) || w.IsFurniture(c) || w.IsDoor(c)) return false;
                foreach (MachineInfo m in w.Machines) if (m.Contains(c) && !own.Contains(m)) return false;
                return w.Clearance(q) >= LayParams.RC || own.Any(m => m.Contains(c));
            }
            // the joins tried: a little way on first, then further, then the whole cord to its far end's fitting, arriving its own way (cut_end_sweep.py's lay)
            var ends = new List<double>();
            foreach (double d in BlendReach) { double s = Math.Min(keep + d, L - BlendTail); if (s > keep + 0.3 && !ends.Contains(s)) ends.Add(s); }
            // the whole cord only on a short lead: a long one keeps the faired cord past the join, its own draw's shape (cords_never_repeat: a whole
            // Dubins lay is one curve per pair of poses, so equal runs side by side came out twins)
            if (L - keep <= BlendWholeMax) ends.Add(L);
            foreach (double s1 in ends)
            {
                bool whole = s1 >= L;
                int k1 = whole ? Q.Count - 1 : Array.BinarySearch(cum, s1);
                if (k1 < 0) k1 = ~k1;
                if (!whole && k1 >= Q.Count - 2) continue;
                V2 b = Q[k1], tb = whole ? b - PointAlong(Q, cum, L - 0.15) : Q[k1 + 1] - Q[k1 - 1];
                if (tb.Len < 1e-9) continue;
                double hb = Math.Atan2(tb.Z, tb.X), old = cum[k1] - cum[k0], turnCap = CordShapeAudit.TotalTurn(Q, k0, k1) + Math.PI / 2;
                foreach (double r in BlendRadii)
                    foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(a, ha, b, hb, r).OrderBy(x => x.Len))
                    {
                        if (dp.Turning > turnCap || dp.Len > old + 2.5) { No("turn/len"); continue; }
                        List<V2> arc = CordShape.Dubins.Sample(a, ha, dp, 0.05);
                        if (arc.Count == 0 || !arc.All(Clear)) { No("ground"); continue; }
                        var R = new List<V2>(Q.Count + arc.Count);
                        R.AddRange(kept);
                        R.Add(a);
                        R.AddRange(arc);
                        for (int k = k1 + 1; k < Q.Count; k++) R.Add(Q[k]);
                        if (whole) R[R.Count - 1] = b;
                        if (!atStart) R.Reverse();
                        if (CordShape.Kinks(R).Count >= kinks) { No("fold"); continue; }
                        if (CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, R) > bad) { No("bend"); continue; }
                        return R;
                    }
            }
            if (why != null) HopWhy("blend " + piece.EndA + "|" + piece.EndB + " none " + string.Join(" ", why.Select(kv => kv.Key + ":" + kv.Value)));
            return null;
        }
        private static V2 PointAlong(List<V2> q, double[] cum, double s)
        {
            int k = Array.BinarySearch(cum, s);
            if (k < 0) k = ~k;
            if (k <= 0) return q[0];
            if (k >= q.Count) return q[q.Count - 1];
            double d = cum[k] - cum[k - 1];
            return d < 1e-12 ? q[k] : q[k - 1] + (q[k] - q[k - 1]) * ((s - cum[k - 1]) / d);
        }
        private static readonly double[] BlendReach = { 0.5, 0.8, 1.2, 1.6, 2.2, 3.0 };
        private const double BlendWholeMax = 3.0;
        private static readonly double[] BlendRadii = { 0.7, 0.85, 1.0, 0.66 };
        /// <summary>The far end's own run a blend never reaches into (a fitting's straight bit, a plug's approach), cells.</summary>
        private const double BlendTail = 0.5;

        /// <summary>The cord at an end the vary passes leave as laid: a strip socket's plug exit (its stiff length, bend or tied loop: the sitting's
        /// last-1.2-cell hook read), else <see cref="FairPin"/>.</summary>
        private static double VaryPin(CordNode nd, BuildOptions opt, Func<Cell, bool> isLive) =>
            (nd.Type == NodeType.Junction || nd.Type == NodeType.Tangle) && opt.PileFor(nd.Cell) == PileArt.Strips ? StripExitKeep : FairPin(nd, isLive);
        private const double StripExitKeep = 1.25;
        /// <summary>A varied lead's room for its own loops over its slack budget, cells (<see cref="CordSlacken.VaryLoop"/>).</summary>
        private const double VaryLoopAllowance = 4.5;

        public static bool DeviceLead(CordNode a, CordNode b) => (a.IsMachine && a.Machine != null) || (b.IsMachine && b.Machine != null);

        /// <summary>
        /// One edge's piece. A draw the cord bars still count against (<see cref="LayFaults"/>) is drawn again from fresh streams of its own key, up to <see cref="LayRedraws"/>
        /// times, and the draw with the fewest faults kept (the first on a tie, so a clean piece is laid exactly as before). Blind cycle 1 over 2000 seeded scenes: 87 of the 115
        /// unforced bends left were in the first sprawl already, where no window <see cref="SmoothBends"/> may lay again rounds them off; another draw of the same edge lies clean.
        /// </summary>
        private static LaidPiece LayEdge(CordWorld w, CordGraph g, CordEdge e, string key, bool parallel, BuildOptions opt,
                                         Func<Cell, bool> isLive)
        {
            LaidPiece best = LayEdgeDraw(w, g, e, key, parallel, opt, isLive);
            DrawTrace?.Invoke(best);
            if (!opt.Lay.FairBends) return best;
            int bestF = LayFaults(w, e, best, out int bestK), plain = bestF - bestK;
            // the draws stop where they stopped before the kink counted (a draw with no bend, slack or excursion fault), or at most KinkRedraws draws on while the
            // chosen draw keeps a kink CordShape.Unkink could not round (a slack bump in a short lead between two kept end runs); the choice weighs the kinks.
            // (A kink that kept the draws going to LayRedraws doubled the slice check's re-lay Build, 16-19 ms to 35 ms.)
            for (int k = 1; k <= LayRedraws && (plain > 0 || (bestK > 0 && k <= KinkRedraws)); k++)
            {
                LaidPiece alt = LayEdgeDraw(w, g, e, key + "~redraw" + k, parallel, opt, isLive);
                DrawTrace?.Invoke(alt);
                int f = LayFaults(w, e, alt, out int kk);
                plain = Math.Min(plain, f - kk);
                // a bend, slack or excursion fault is never traded for kinks: fewer of those first, then fewer kinks (the geometry suite's ratchet of 0 bends)
                if (f - kk < bestF - bestK || (f - kk == bestF - bestK && kk < bestK)) { best = alt; bestF = f; bestK = kk; }
            }
            return best;
        }

        /// <summary>How many times a heap cable's walk (<see cref="TanglePiece"/>) may be walked again when the bar counts a bend on it.</summary>
        public const int HeapRedraws = 12;

        /// <summary>The radii of a coil a redrawn heap cable may leave its plug by (<see cref="HeapEscape"/>), cells: the bar's broad loop is 0.45 or wider.</summary>
        private static readonly double[] HeapEscapeCoilR = { 0.5, 0.58, 0.65 };

        /// <summary>How many times <see cref="LayEdge"/> may draw a faulted piece again.</summary>
        public const int LayRedraws = 8;
        /// <summary>The draws a kink alone may ask for (<see cref="LayEdge"/>): the region sweep round station 3 (2026-11-22) left 31 kinks in 128 worlds with none
        /// and 0 with all eight, which held one Build over the slice check's 30 ms bound.</summary>
        public const int KinkRedraws = 2;

        /// <summary>What the cord bars count against a laid piece: each unforced bend (<see cref="CordShapeAudit.Why"/>, its tied loops left out), each unforced kink
        /// (<see cref="CordShapeAudit.KinkWhy"/>), each strand with a chord of two
        /// cells or more drawn under <see cref="CordSlacken.Bar"/> times it, and a first strand that never strays <see cref="CordSlacken.MinExcursion"/> off a conduit line of more
        /// than four cells (cords_lie_slack, no_unforced_sharp_turn).</summary>
        internal static int LayFaults(CordWorld w, CordEdge e, LaidPiece p) => LayFaults(w, e, p, out _);

        /// <summary><see cref="LayFaults"/>, and how many of them are kinks (<paramref name="kinks"/>).</summary>
        internal static int LayFaults(CordWorld w, CordEdge e, LaidPiece p, out int kinks)
        {
            int f = 0;
            kinks = 0;
            List<V2> line = null;
            for (int si = 0; si < p.Strands.Count; si++)
            {
                f += StrandFaults(w, e, p, p.Strands[si], si, ref line, kinks: false);
                CordStrand s = p.Strands[si];
                if (!UnkinkOff && s.Pts != null && s.Pts.Count >= 3 && !s.Lifted) kinks += CordShapeAudit.UnforcedKinks(w, p.EndA, p.EndB, s.Pts, s.Ties);
            }
            f += kinks;
            return f;
        }
        /// <summary><see cref="LayFaults"/> of one strand (<paramref name="si"/> its index; <paramref name="line"/> the edge's conduit line, read once).</summary>
        private static int StrandFaults(CordWorld w, CordEdge e, LaidPiece p, CordStrand s, int si, ref List<V2> line, bool kinks = true)
        {
            int f = 0;
            if (s.Pts == null || s.Pts.Count < 3 || s.Lifted) return 0;
            foreach (CordShapeAudit.Bend b in CordShapeAudit.Bends(s.Pts, s.Ties))
                if (CordShapeAudit.Why(w, p.EndA, p.EndB, s.Pts, b) == "unforced") f++;
            // a kink no wall or machine forces (no_kink, the owner's walk of 2026-11-22): a draw that keeps one loses to one that does not
            if (kinks && !UnkinkOff) f += CordShapeAudit.UnforcedKinks(w, p.EndA, p.EndB, s.Pts, s.Ties);
            if (s.OverFace || s.DiveA || s.DiveB) return f;
            double ch = V2.Dist(s.Pts[0], s.Pts[s.Pts.Count - 1]);
            if (ch >= 2 && Geo.Length(s.Pts) < CordSlacken.Bar * ch) f++;
            if (si == 0)
            {
                line = line ?? ConduitLine(e);
                if (line != null && line.Count >= 6 && CordSlacken.Excursion(s.Pts, line) < CordSlacken.MinExcursion) f++;
            }
            return f;
        }

        private static LaidPiece LayEdgeDraw(CordWorld w, CordGraph g, CordEdge e, string key, bool parallel, BuildOptions opt,
                                             Func<Cell, bool> isLive)
        {
            LayParams prm = opt.Lay;
            CordNode na = g.Nodes[e.A], nb = g.Nodes[e.B];
            // a cord to a cut end keeps its length for the end's limp curl or writhing tail
            if ((na.Type == NodeType.Terminal && !na.Seam) || (nb.Type == NodeType.Terminal && !nb.Seam)) prm = prm.WithoutShortBow();
            var piece = new LaidPiece
            {
                Owner = na.Cell.CompareTo(nb.Cell) <= 0 ? na.Cell : nb.Cell,
                EndA = na.OracleName + ":" + na.Cell.X + "," + na.Cell.Z,
                EndB = nb.OracleName + ":" + nb.Cell.X + "," + nb.Cell.Z
            };
            CordRng rr = CordRng.Of(opt.Seed, "cord", key);
            var mids = new List<KeyValuePair<V2, WaypointKind>>();
            foreach (V2 k in e.Knots) mids.Add(new KeyValuePair<V2, WaypointKind>(k, WaypointKind.Knot));
            if (parallel && e.Via.Count > 0)
            {
                VId mid = e.Via[e.Via.Count / 2];
                if (mid.T == 'c') mids.Add(new KeyValuePair<V2, WaypointKind>(mid.A.Centre, WaypointKind.Via));
            }
            MachineInfo ma = na.IsMachine ? na.Machine : null, mb = nb.IsMachine ? nb.Machine : null;
            Func<Cell, bool> exempt = c => (ma != null && ma.Contains(c)) || (mb != null && mb.Contains(c));
            CordPlan pl = CordPlanner.Plan(w, e.PA, e.PB, mids, opt.DiveThrough, exempt, diveShort: true);
            piece.Unroutable = !pl.Ok;
            if (pl.Ok && pl.Dives.Count > 0) return LayDiving(w, g, e, key, opt, isLive, piece, pl, na, nb);
            List<V2> C = CordPlanner.RoundCorners(pl.Points);
            CordLayer.ProjectOut(w, C);
            double L = Geo.Length(C);
            int n = rr.Int(prm.CordsMin, Math.Max(prm.CordsMin, prm.CordsMax));
            // round 3 (owner 2026-10-04, station 9: "very odd triple cords going a short distance from the wall to a lamp.
            // Should just be one cord"): a device's own lead is ONE cord into its one plug; bundles stay between junctions,
            // stubs and conduit ends. The draw above still runs, so every later seeded value is unchanged.
            if (DeviceLead(na, nb)
                || ((na.Type == NodeType.Junction || na.Type == NodeType.Tangle) && opt.PileFor(na.Cell) == PileArt.Strips)
                || ((nb.Type == NodeType.Junction || nb.Type == NodeType.Tangle) && opt.PileFor(nb.Cell) == PileArt.Strips)) n = 1;
            double slack = rr.Range(prm.SlackLo, prm.SlackHi) * prm.SlackScale;
            double maxExtra = prm.SlackScale <= 0 ? 0 : Math.Min(Math.Max(slack * L, prm.MinExtra * Math.Min(1, prm.SlackScale)), prm.MaxExtra);
            int limpSideA = CordRng.Of(opt.Seed, "limp", na.Cell.X, na.Cell.Z).Sign();
            int limpSideB = CordRng.Of(opt.Seed, "limp", nb.Cell.X, nb.Cell.Z).Sign();
            double laid = 0;
            // the side a slackened lead's lobe tries first: one draw for the edge, so a bundle sags together (a fresh stream: every draw above is unchanged)
            int slackSide = CordRng.Of(opt.Seed, "slacken", key).Sign();
            List<V2> nub = StripNub(g, e, opt) ?? (prm.FairBends ? BoxNub(w, g, e, opt) : null);
            if (nub != null)
            {
                n = 1;
                // Nubs skip the ordinary shaping pipeline below, but still need its final repair.
                if (prm.FairBends || FinalKinkLog) nub = FinalCurvature(w, g, e, nub, null, key, allowRepair: prm.FairBends);
            }
            for (int i = 0; i < n; i++)
            {
                if (nub != null)
                {
                    piece.Strands.Add(new CordStrand { Pts = nub, S0 = rr.Value(), Lay = "nub" });
                    laid += Geo.Length(nub);
                    continue;
                }
                double lat = n == 1 ? 0 : (i - (n - 1) / 2.0) * 0.1;
                double[] cl = Geo.CumLen(C);
                var P = new List<V2>(C.Count);
                for (int k = 0; k < C.Count; k++)
                {
                    Geo.TanNorm(C, k, out V2 t, out V2 nn);
                    double ramp = Math.Min(1, Math.Min(cl[k], L - cl[k]) / 0.3) * 0.6 + 0.4;
                    P.Add(C[k] + nn * (lat * ramp));
                }
                SettleStats settle = null;
                if (pl.Ok && L > 1.2 && prm.SlackScale > 0)
                    P = SprawlOnce(w, P, C, prm, slack, maxExtra, opt.Seed, key, i, n, null, out settle);
                else
                {
                    int sgn = rr.Sign();
                    for (int k = 0; k < P.Count; k++)
                    {
                        Geo.TanNorm(C, k, out V2 t, out V2 nn);
                        P[k] = P[k] + nn * (0.12 * Math.Sin(Math.PI * cl[k] / Math.Max(L, 1e-6)) * sgn);
                    }
                    CordLayer.ProjectOut(w, P);
                }
                for (int k = 0; k < e.Knots.Count; k++)
                    P = CordLayer.SpliceLoop(w, P, e.Knots[k], CordRng.Of(opt.Seed, "knot", key, i, k), (prm.FairBends ? 0.5 : 0.28) + 0.06 * i);
                // every end arrives the way its art expects (junction arm, plug, stub, conduit end)
                P = AttachEnd(w, g, e, true, P, i, n, opt);
                P = AttachEnd(w, g, e, false, P, i, n, opt);
                // terminal ends: dead = limp curl; live = straight (sparks come from the registry)
                if (na.Type == NodeType.Terminal && !na.Seam && !isLive(na.Cell)) CordLayer.LimpTail(w, P, false, limpSideA, i);
                if (nb.Type == NodeType.Terminal && !nb.Seam && !isLive(nb.Cell)) CordLayer.LimpTail(w, P, true, limpSideB, i);
                // the floor rule (risk register row 2): if anything still sits in an unwalkable cell,
                // fall back to the planned centreline rather than draw a cord through a wall
                bool fell = false;
                if (P.Skip(1).Take(Math.Max(0, P.Count - 2)).Any(q => !w.IsWalkable(q.Floor)))
                {
                    P = new List<V2>(C);
                    P = AttachEnd(w, g, e, true, P, i, n, opt);
                    P = AttachEnd(w, g, e, false, P, i, n, opt);
                    fell = true;
                }
                // the loops and the settle leave folds a cord cannot make: its ribbon spikes there (live, a real colony: 2.9 a strand)
                if (!fell) P = CordShape.Unfold(w, P, LimpSkip(na, nb, isLive));
                StepTrace?.Invoke("unfold", piece.EndA, piece.EndB, P);
                // a cord to a cut end keeps its old lay, as it keeps its length (ShortBow): its live run, limp curl and writhing tail are break_live_and_dead_ends_differ's art
                bool cutEnd = (na.Type == NodeType.Terminal && !na.Seam) || (nb.Type == NodeType.Terminal && !nb.Seam);
                if (!fell && prm.FairBends && !cutEnd) P = CordShape.Fair(w, P, FairPin(na, isLive), FairPin(nb, isLive), CordShapeAudit.OwnMachines(w, piece.EndA, piece.EndB));
                else if (!fell && prm.FairBends && L >= CutFairMinPath)
                {
                    // a cut lead is faired too (blind cycle 1: its mid-cord bends were never eased), its cut end's run kept (CutPin) and its loops left whole
                    // (it keeps its length), unless the fairing folds it where its kept run meets the faired cord (the shape check read 24 folds in 115 strands there)
                    List<V2> faired = CordShape.Fair(w, P, CutPin(na, isLive), CutPin(nb, isLive), CordShapeAudit.OwnMachines(w, piece.EndA, piece.EndB), cutLoops: false);
                    int kinksNow = CordShape.Kinks(P).Count;
                    if (CordShape.Kinks(faired).Count > kinksNow)
                    {
                        // the fold sits where the kept run meets the faired cord: lay that join again leaving the kept run's own heading (BlendCutRun)
                        List<V2> blended = faired;
                        // from the end of the whole kept run first, else from the end of the live run's own art (FairPin): the old lay can curve in its
                        // last 0.4 cell so far round that no join from there clears (blind cycle 1, seed 6520), and the bar reads that cell as the cut end's own
                        if (na.Type == NodeType.Terminal && !na.Seam) blended = BlendCutRun(w, P, blended, true, piece, CutKeep) ?? BlendCutRun(w, P, blended, true, piece, FairPin(na, isLive)) ?? blended;
                        if (nb.Type == NodeType.Terminal && !nb.Seam) blended = BlendCutRun(w, P, blended, false, piece, CutKeep) ?? BlendCutRun(w, P, blended, false, piece, FairPin(nb, isLive)) ?? blended;
                        faired = blended;
                    }
                    if (CordShape.Kinks(faired).Count <= kinksNow) P = faired;
                    StepTrace?.Invoke("cutfair", piece.EndA, piece.EndB, P);
                }
                // a machine whose art stops short of its footprint edge (solar panel legs): run the cord on under the
                // art so it visibly goes INTO the graphic (owner review 2026-10-04 B10). Appended after the floor rule:
                // these points lie inside the machine's own footprint by design.
                if (na.IsMachine && na.Machine != null) P = IntoArt(P, true, na.Machine, g.Slides(na.Machine), ArmInto(g, e, true, opt));
                if (nb.IsMachine && nb.Machine != null) P = IntoArt(P, false, nb.Machine, g.Slides(nb.Machine), ArmInto(g, e, false, opt));
                // round 4: a cord into a wall/rock face runs on under the wall to just past the face line, so it meets the
                // plate (drawn inside the wall from the face, WallMount) with no strip of bare floor between; the wall hides
                // the overrun. Appended after the floor rule like IntoArt: these points lie in the wall cell by design.
                P = PastFace(P, true, na);
                P = PastFace(P, false, nb);
                // Solve a short device lead's headings together using fresh machine
                // entry geometry and a straight tail to its art base.
                List<V2> joint = !fell && prm.FairBends && !cutEnd && n == 1 && L <= HopMaxPath
                    ? PinnedDeviceCurve(w, g, e, P, opt) : null;
                bool jointFit = joint != null;
                if (jointFit) P = joint;
                // a short cord that still bends sharp where nothing makes it (never_taut_straight_cord) is laid again whole, fitting to fitting; a cord that passes keeps its lay
                string lay = fell ? "fell" : jointFit ? "joint" : "routed";
                // a bundle's strands too (blind cycle 1: two boxes a cell apart S-hooked every strand of their bundle), each from its own draw so they part
                if (!jointFit && !fell && prm.FairBends && !cutEnd && (n == 1 || !DeviceLead(na, nb)) && L <= HopMaxPath && (CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, P) > 0 || (n == 1 && CordShapeAudit.FittingsForce(P))))
                {
                    List<V2> hop = HopWhole(w, g, e, C, opt, piece, i == 0 ? key : key + "#" + i, isLive);
                    if (hop != null) { P = hop; lay = "hop"; }
                }
                // any cord the bar still counts against: each sharp bend re-laid round, its window of cord either side laid again as a Dubins path (a hairpin becomes a round loop)
                if (!jointFit && !fell && prm.FairBends) P = SmoothBends(w, g, e, piece, P, na, nb, isLive);
                StepTrace?.Invoke("smooth", piece.EndA, piece.EndB, P);
                List<CordTie> ties = null;
                if (!jointFit && !fell && prm.FairBends)
                {
                    P = PlugExits(w, g, e, piece, P, opt, true, true, out ties);
                    P = RoundLampArrival(w, g, e, P, ties, true);
                    P = RoundLampArrival(w, g, e, P, ties, false);
                }
                if (prm.FairBends || FinalKinkLog)
                    P = FinalCurvature(w, g, e, P, ties, key, i, allowRepair: prm.FairBends && !jointFit);
                    StepTrace?.Invoke("final", piece.EndA, piece.EndB, P);
                piece.Strands.Add(new CordStrand { Pts = P, S0 = rr.Value(), FellBack = fell, Settle = settle, DoorStrays = CordShape.DoorStrays(w, P, C), Ties = ties, Lay = (cutEnd ? "cut-" : "") + lay });
                laid += Geo.Length(P);
            }
            piece.PathLen = L;
            piece.LaidRatio = n > 0 ? laid / n / Math.Max(L, 1e-6) : 0;
            EndDecor(w, g, e, e.A, na, piece, true, opt, isLive);
            EndDecor(w, g, e, e.B, nb, piece, false, opt, isLive);
            SeatPlugTails(g, e, piece, opt);
            // the 1.4x slack bar holds for every cord, a short lead's too (owner by card 2026-11-14, "Loosen the short cords"): a strand still drawn near its chord keeps
            // its fitted, seated ends and takes a lobe or a broad loop between them (CordSlacken). A bend the bar still counts on any cord, a cut end's included, is
            // eased in place first. Last, so no later step undoes either; a cord to a cut end keeps its old length (ShortBow, above).
            if (prm.FairBends)
            {
                bool cut = (na.Type == NodeType.Terminal && !na.Seam) || (nb.Type == NodeType.Terminal && !nb.Seam);
                Func<V2, bool> off = null;
                List<V2> line = null;
                // every fitted end is laid to its stub BEFORE the slack is laid, and the stub's own run is that end's pin through the passes
                // below. (They ran before the fitting's lay, pinned 0.2 from the end whatever the fitting: a box's short lead to its
                // machine leaned out of the arm, the slack pass tied its loop a quarter cell from the box, and the last pass then had no
                // cord left to join with: 16 degrees off the arm, twice on the owner's review map under the Scrapper look.)
                FitEnds(w, g, e, piece, na, nb, isLive, opt, SlackClear(g, e, opt));
                Func<CordStrand, bool, StubArt.Stub> stubOf = StubPicker(w, g, e, piece, na, nb, opt);
                double StubPin(CordStrand s, bool atStart)
                {
                    CordNode nd = atStart ? na : nb;
                    if (stubOf == null || (nd.Type == NodeType.Terminal && !nd.Seam) || (atStart ? s.DiveA : s.DiveB) || UnderOwnMachine(nd, atStart ? nb : na)) return 0;
                    StubArt.Stub st = stubOf(s, atStart);
                    if (st == null || !OnStub(s.Pts, atStart, st, CordEndAudit.SlopeMaxDeg / 2)) return 0;
                    double run = StubRun(atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1], st);
                    return run <= 0 ? 0 : run + CordLiveEnd.Step;
                }
                foreach (CordStrand s in piece.Strands)
                {
                    if (s.Lifted || s.OverFace || s.Pts == null || s.Pts.Count < 3) continue;
                    off = off ?? SlackClear(g, e, opt);
                    // a strand the floor rule laid on its planned centreline (FellBack) is a taut straight cord; it takes the slack lobe too, on clear ground
                    // (blind cycle 1, 2000 seeded scenes: 2 of the 7 strands under 1.4, a 6-cell rod to a heap's port), and nothing else
                    // a plug end SeatPlugTails laid along its axis keeps that run, past its boot by the slope chord (a Modern corner wall plug's seat was re-bent
                    // here and left 51-63 deg off its slope: RIMMANDRAKE_FINISH_SLACK_TONIGHT_TWO_DECIDERS_RED_AT_CERTIFICATE)
                    double seatA = Math.Max(SeatedPin(piece, opt, s.Pts, true), StubPin(s, true)), seatB = Math.Max(SeatedPin(piece, opt, s.Pts, false), StubPin(s, false));
                    List<V2> eased = s.FellBack ? null : CordSlacken.Unbend(w, s.Pts, Math.Max(FairPin(na, isLive), seatA), Math.Max(FairPin(nb, isLive), seatB), piece.EndA, piece.EndB, off, s.Ties, s.WhipA, s.WhipB,
                                                        // (an end laid on its stub keeps the stub's run: the window never starts at its tip.
                                                        // It did, and bent a box arm's lead to a mast's foot 31 degrees off the arm.)
                                                        FittedTip(na, opt) && StubPin(s, true) == 0, FittedTip(nb, opt) && StubPin(s, false) == 0);
                    if (eased != null) { s.Pts = eased; s.Lay += "+unbend"; }
                    StepTrace?.Invoke("unbend", piece.EndA, piece.EndB, s.Pts);
                    // a cut end's lead is slack too (cords_lie_slack names no exception; blind cycle 1 found 6 of 679 under 1.4, every one a cut lead): its
                    // limp curl or live run is pinned (FairPin) and its writhing tail kept whole (WhipA/WhipB), the lobe lies between
                    line = line ?? ConduitLine(e);
                    var slackTies = new List<CordTie>();
                    List<V2> loose = CordSlacken.Slacken(w, s.Pts, Math.Max(CutPin(na, isLive), seatA), Math.Max(CutPin(nb, isLive), seatB), piece.EndA, piece.EndB, off, s.Ties, slackSide, s.WhipA, s.WhipB, line,
                                                         jitter: CordRng.Of(opt.Seed, "slackshape", key, piece.Strands.IndexOf(s)),
                                                         // the tied loop only on a lead between two fittings (they can hold most of its cord); a cut lead keeps its lay
                                                         tieInto: cut ? null : slackTies);
                    if (loose != null) { s.Pts = loose; s.Lay += slackTies.Count > 0 ? "+slack-tied" : "+slack"; }
                    if (slackTies.Count > 0)
                    {
                        (s.Ties = s.Ties ?? new List<CordTie>()).AddRange(slackTies);
                        foreach (CordTie t in slackTies) piece.Decals.Add(new CordDecal(DecalKind.CableTie, t.At, t.Angle, CableTieScale));
                    }
                    StepTrace?.Invoke("slack", piece.EndA, piece.EndB, s.Pts);
                    // a short lead's shape from its own draw (cords_never_repeat; the owner's card exempts cords under 3 cells): equal runs side by side otherwise
                    // settle to one curve, the room clamping every excursion alike (blind cycle 1)
                    if (!cut && !s.FellBack && s.WhipA == 0 && s.WhipB == 0 && L >= VaryMinPath && L < VaryMaxPath && !s.Lay.StartsWith("nub", StringComparison.Ordinal))
                    {
                        // the length a varied lead may come to: its slack budget (path and MaxExtra) and a loop's worth, under the fuzz's own limit
                        double most = 1.25 * (L + prm.MaxExtra) + VaryLoopAllowance;
                        int si = piece.Strands.IndexOf(s);
                        double va = Math.Max(VaryPin(na, opt, isLive), seatA), vb = Math.Max(VaryPin(nb, opt, isLive), seatB);
                        List<V2> pre = s.Pts;
                        // CordSlacken moves the ties list it is handed by the length it adds, and only when it returns a lay: a lay this pass then leaves
                        // (too long, below) or the twin shapes (laid from this cord on other streams) must not leave the strand's tied loops moved off the cord
                        List<CordTie> preTies = s.Ties == null ? null : new List<CordTie>(s.Ties);
                        List<V2> varied = CordSlacken.Slacken(w, s.Pts, va, vb, piece.EndA, piece.EndB, off, s.Ties, slackSide, 0, 0, line,
                                                              CordRng.Of(opt.Seed, "vary", key, si), maxAudits: CordSlacken.VaryAudits);
                        if (varied != null && Geo.Length(varied) <= most) { s.Pts = varied; s.Lay += "+vary"; }
                        else if (varied != null && preTies != null) for (int ti = 0; ti < preTies.Count; ti++) s.Ties[ti] = preTies[ti];
                        List<V2> looped = CordSlacken.VaryLoop(w, s.Pts, va, vb, piece.EndA, piece.EndB, off, s.Ties,
                                                              CordRng.Of(opt.Seed, "varyloop", key, si), CordSlacken.VaryLoopP, most);
                        if (looped != null) { s.Pts = looped; s.Lay += "+loop"; }
                        List<V2> looped2 = looped == null ? null : CordSlacken.VaryLoop(w, s.Pts, va, vb, piece.EndA, piece.EndB, off, s.Ties,
                                                              CordRng.Of(opt.Seed, "varyloop2", key, si), CordSlacken.VaryLoop2P, most);
                        if (looped2 != null) { s.Pts = looped2; s.Lay += "+loop"; }
                        StepTrace?.Invoke("vary", piece.EndA, piece.EndB, s.Pts);
                        // the first strand's ~twin shapes, the same passes from the same lay on other streams, for the twin pass to choose among (PartTwins)
                        if (si == 0)
                        {
                            piece.Varied = true;
                            piece.TwinPts = new List<V2>[TwinTries];
                            piece.TwinTies = new List<CordTie>[TwinTries];
                            int own = StrandFaults(w, e, piece, s, 0, ref line);
                            for (int t = 0; t < TwinTries; t++)
                            {
                                string tk = key + "~twin" + (t + 1);
                                List<V2> Q = pre;
                                List<CordTie> qt = preTies == null ? null : new List<CordTie>(preTies);   // this shape's own tied loops, from the cord it is laid from
                                List<V2> qv = CordSlacken.Slacken(w, Q, va, vb, piece.EndA, piece.EndB, off, qt, slackSide, 0, 0, line,
                                                                  CordRng.Of(opt.Seed, "vary", tk, 0), maxAudits: CordSlacken.VaryAudits);
                                if (qv != null && Geo.Length(qv) <= most) Q = qv;
                                else if (qv != null && preTies != null) qt = new List<CordTie>(preTies);
                                List<V2> q1 = CordSlacken.VaryLoop(w, Q, va, vb, piece.EndA, piece.EndB, off, qt, CordRng.Of(opt.Seed, "varyloop", tk, 0), CordSlacken.VaryLoopP, most);
                                if (q1 != null) Q = q1;
                                List<V2> q2 = q1 == null ? null : CordSlacken.VaryLoop(w, Q, va, vb, piece.EndA, piece.EndB, off, qt, CordRng.Of(opt.Seed, "varyloop2", tk, 0), CordSlacken.VaryLoop2P, most);
                                if (q2 != null) Q = q2;
                                if (Q.Count >= 4 && !ReferenceEquals(Q, pre) && StrandFaults(w, e, piece, s.With(Q, qt), 0, ref line) <= own) { piece.TwinPts[t] = Q; piece.TwinTies[t] = qt; }
                            }
                        }
                    }
                    StepTrace?.Invoke(piece.TwinPts != null && ReferenceEquals(s, piece.Strands[0]) ? "twin" : "vary", piece.EndA, piece.EndB, s.Pts);
                }
            }
            LiveEnds(w, piece, na, nb, isLive, opt, OtherBoxClear(g, e), StubPicker(w, g, e, piece, na, nb, opt));
            StepTrace?.Invoke("live", piece.EndA, piece.EndB, piece.Strands.Count > 0 ? piece.Strands[0].Pts : null);
            FitEnds(w, g, e, piece, na, nb, isLive, opt, SlackClear(g, e, opt));
            StepTrace?.Invoke("fit", piece.EndA, piece.EndB, piece.Strands.Count > 0 ? piece.Strands[0].Pts : null);
            UnkinkPiece(w, g, e, piece, na, nb, opt, isLive);
            AlignFrayDecals(piece, na, nb, isLive);
            StepTrace?.Invoke("unkink", piece.EndA, piece.EndB, piece.Strands.Count > 0 ? piece.Strands[0].Pts : null);
            // corridor: path bounding box expanded by 3 cells (§8.2.7)
            double x0 = double.MaxValue, z0 = double.MaxValue, x1 = double.MinValue, z1 = double.MinValue;
            foreach (CordStrand s in piece.Strands)
                foreach (V2 p in s.Pts) { x0 = Math.Min(x0, p.X); z0 = Math.Min(z0, p.Z); x1 = Math.Max(x1, p.X); z1 = Math.Max(z1, p.Z); }
            // and the twin shapes, so a change under one re-lays the lead (a twin piece is only ever its base's)
            if (piece.TwinPts != null)
                foreach (List<V2> q in piece.TwinPts)
                    if (q != null) foreach (V2 p in q) { x0 = Math.Min(x0, p.X); z0 = Math.Min(z0, p.Z); x1 = Math.Max(x1, p.X); z1 = Math.Max(z1, p.Z); }
            if (x0 > x1) { x0 = x1 = e.PA.X; z0 = z1 = e.PA.Z; }
            piece.CX0 = Math.Max(0, (int)Math.Floor(x0) - 3);
            piece.CZ0 = Math.Max(0, (int)Math.Floor(z0) - 3);
            piece.CX1 = Math.Min(w.Width - 1, (int)Math.Floor(x1) + 3);
            piece.CZ1 = Math.Min(w.Height - 1, (int)Math.Floor(z1) + 3);
            // an unroutable piece (dive-through off) may find a route through a door or gap opened anywhere: like a dived
            // piece its corridor is the whole map, so it is re-planned on any walkability change (Codex review 2026-11-09)
            if (piece.Unroutable) { piece.CX0 = 0; piece.CZ0 = 0; piece.CX1 = w.Width - 1; piece.CZ1 = w.Height - 1; }
            return piece;
        }

        /// <summary>
        /// A spur's spare cord as one loose loop out of its junction box, through an arm of its own. It left the box's middle from under the art, off a side
        /// with no arm (the box's art has no way in there; the stub rule read its ends against the arms either side, a quarter cell off their lines:
        /// RIMMANDRAKE_FIX_GSS_BOX_ARMS_OFF_SLOPE_IN_CROWDS). Now it is a cord like any other at the box: the box draws an arm on the side the needless
        /// conduit ran (else another side no cord leaves by: PoseJunction reads <see cref="CordGraph.SpurHanks"/>), both legs lie in that arm side by side,
        /// leave its tip straight (the stub's own run), and the loop between is one round turn (Dubins, right-left-right or its mirror) of
        /// <see cref="SpurHankR"/>, on open floor and <see cref="SpurKeepOff"/> off every other box, strip, plate and cut end. Where no side has room the
        /// spare cord is not drawn and the box has no arm for it. Reads the graph and its world only, so the graph worker and the caller agree.
        /// </summary>
        internal static List<V2> SpurHank(CordWorld w, CordGraph g, VId v, CordNode j, List<Cell> spur, CordRng r, List<V2> used, out V2 arm)
        {
            arm = default(V2);
            if (j.IsBlob || spur == null || spur.Count == 0) return null;
            Cell c = j.Cell;
            Cell near = spur.OrderBy(q => Math.Abs(q.X - c.X) + Math.Abs(q.Z - c.Z)).First();
            V2 own = Snap4(new V2(near.X - c.X, near.Z - c.Z));
            var sides = new List<V2> { own };
            foreach (V2 d in new[] { new V2(1, 0), new V2(0, 1), new V2(-1, 0), new V2(0, -1) }) if (V2.Dist(d, own) > 0.1) sides.Add(d);
            var others = new List<V2>();
            foreach (KeyValuePair<VId, CordNode> kv in g.NodesNear(c.X - 3, c.Z - 3, c.X + 3, c.Z + 3))
            {
                if (kv.Key.Equals(v)) continue;
                if (kv.Value.Type == NodeType.Tangle && kv.Value.Cells != null) foreach (Cell q in kv.Value.Cells) others.Add(q.Centre);
                else others.Add(kv.Value.Pos);
            }
            bool Ok(V2 q)
            {
                Cell f = q.Floor;
                if (!w.IsWalkable(f) || w.IsFurniture(f) || w.IsDoor(f) || w.Clearance(q) < LayParams.RC) return false;
                foreach (MachineInfo m in w.Machines) if (m.Contains(f) || UnderLampArt(m, f)) return false;
                foreach (V2 o in others) if (V2.Dist(q, o) < SpurKeepOff) return false;
                return true;
            }
            int sg = r.Sign();
            double tip = StubArt.BoxArm * JunctionScale, run = CordEndAudit.SlopeChord + 2 * CordLiveEnd.Step, half = 0.015;
            var all = new List<CordShape.Dubins.Path>(6);
            foreach (double rad in SpurHankR)
                foreach (V2 n in sides)
                {
                    if (used.Any(u => V2.Dist(u, n) < 0.1)) continue;
                    foreach (int side in new[] { sg, -sg })
                    {
                        // the leg that leaves lies on the side the loop first turns to, so the two legs never cross
                        V2 t = n.Perp * side;
                        V2 s1 = j.Pos + n * ArmTuck + t * half, a1 = j.Pos + n * (tip + run) + t * half;
                        V2 s2 = j.Pos + n * ArmTuck - t * half, a2 = j.Pos + n * (tip + run) - t * half;
                        double hn = Math.Atan2(n.Z, n.X);
                        foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(a1, hn, a2, hn + Math.PI, rad, all))
                        {
                            if (dp.Word < 4 || dp.P < Math.PI) continue;      // the round loop only
                            List<V2> loop = CordShape.Dubins.Sample(a1, hn, dp, CordLiveEnd.Step);
                            if (loop.Count < 8) continue;
                            // out on the side it leaves by
                            V2 first = loop[Math.Min(loop.Count - 1, 4)] - a1;
                            if (first.X * t.X + first.Z * t.Z < 0) continue;
                            loop[loop.Count - 1] = a2;
                            if (!loop.All(Ok)) continue;
                            // kept only where the bend bar reads it clean (as the old loop was)
                            if (CordShapeAudit.Unforced(w, null, null, loop) > 0) continue;
                            var o = new List<V2>(loop.Count + 12);
                            int k = Math.Max(1, (int)Math.Round(V2.Dist(s1, a1) / CordLiveEnd.Step));
                            for (int i = 0; i <= k; i++) o.Add(s1 + (a1 - s1) * (i / (double)k));
                            o.AddRange(loop);
                            for (int i = 1; i <= k; i++) o.Add(a2 + (s2 - a2) * (i / (double)k));
                            arm = n;
                            return o;
                        }
                    }
                }
            return null;
        }

        /// <summary>The round turn a spur's loop tries, cells, broadest first: past the bend bar's 0.45 loop radius, so not a tight pigtail.</summary>
        private static readonly double[] SpurHankR = { 0.5, 0.46 };
        /// <summary>How far a spur's loop keeps off another box, strip, plate or cut end, cells.</summary>
        private const double SpurKeepOff = 0.6;

        /// <summary>
        /// Each bend the bar counts against a laid strand (<see cref="CordShapeAudit.Unforced"/>), re-laid round: the cord from a little before it to a little after is laid again as
        /// a Dubins path between its own poses there, no tighter than <see cref="HeapTurnR"/>, so a hairpin or a squashed double-back becomes a smooth bend or a whole round loop
        /// (the north star's loop, which the bar does not count). A window keeps clear of walls, furniture, machines and doors the cord did not go through, never reaches into an end's
        /// fitting (a cut end's live run, limp curl and writhing tail least of all), and is kept only when the strand's count drops and it draws no straight rod. Live pass 18: a
        /// generator's long lead hooked a cell short of its plug, a wall plate's cord doubled back flat beside its loops.
        /// </summary>
        private static List<V2> SmoothBends(CordWorld w, CordGraph g, CordEdge e, LaidPiece piece, List<V2> P, CordNode na, CordNode nb, Func<Cell, bool> isLive)
        {
            int bad = CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, P);
            if (bad == 0 || P.Count < 8) return P;
            var doors = new HashSet<Cell>();
            foreach (V2 q in P) if (w.IsDoor(q.Floor)) doors.Add(q.Floor);
            List<V2> boxes = OtherBoxes(g, e);
            MachineInfo ownA = na.IsMachine ? na.Machine : null, ownB = nb.IsMachine ? nb.Machine : null;
            Func<V2, bool> clear = q =>
            {
                Cell c = q.Floor;
                if (!w.IsWalkable(c) || w.IsFurniture(c) || (w.IsDoor(c) && !doors.Contains(c))) return false;
                foreach (MachineInfo m in w.Machines) if (m.Contains(c) || (m != ownA && m != ownB && UnderLampArt(m, c))) return false;
                foreach (V2 bx in boxes) if (V2.Dist(q, bx) < BoxKeepOff) return false;
                return w.Clearance(q) >= LayParams.RC;
            };
            // where each end's fitting is along the strand: a machine's plug point (its run on under the art left alone), a wall plate's face, else the strand's end
            int FitIndex(CordNode nd, bool first)
            {
                MachineInfo m = nd.IsMachine ? nd.Machine : null;
                bool Inside(V2 q) => (m != null && m.Contains(q.Floor)) || !w.IsWalkable(q.Floor);
                int k = first ? 0 : P.Count - 1;
                if (first) while (k < P.Count - 1 && Inside(P[k])) k++;
                else while (k > 0 && Inside(P[k])) k--;
                return k;
            }
            bool cutA = na.Type == NodeType.Terminal && !na.Seam, cutB = nb.Type == NodeType.Terminal && !nb.Seam;
            bool machA = na.IsMachine && na.Machine != null, machB = nb.IsMachine && nb.Machine != null;
            double rodNow = CordShapeAudit.LongestRod(P, out _);
            for (int round = 0; round < SmoothRounds && bad > 0; round++)
            {
                double[] cum = Geo.CumLen(P);
                double L = cum[cum.Length - 1];
                int fa = FitIndex(na, true), fb = FitIndex(nb, false);
                if (fb - fa < 6) break;
                // a cut end's live run, limp curl and writhing tail are never laid again; a fitting's straight bit (a plug's: none, it goes on under the art) is its own
                double lo = cum[fa] + (cutA ? 1.6 : machA ? 0 : FitStraight), hi = cum[fb] - (cutB ? 1.6 : machB ? 0 : FitStraight);
                CordShapeAudit.Bend? worst = null;
                foreach (CordShapeAudit.Bend b in CordShapeAudit.Bends(P))
                    if (CordShapeAudit.Why(w, piece.EndA, piece.EndB, P, b) == "unforced") { worst = b; break; }
                if (worst == null) break;
                double S = worst.Value.S;
                // a re-lay stays by the cord it replaces: it may round a bend off, not go somewhere new (a ring out over the mast's wires, a loop
                // round a post or across a neighbour's cord: blind judge p18b, every look)
                var by = new PtGrid(P, SmoothStray);
                List<V2> best = null;
                int bestBad = bad;
                var why = HopWhy == null ? null : new Dictionary<string, int>();
                void No(string t) { if (why != null) why[t] = why.TryGetValue(t, out int k) ? k + 1 : 1; }
                double bestCost = double.MaxValue;
                foreach (var (wa, wb) in SmoothWindows)
                {
                    double s0 = S - wa, s1 = S + wb;
                    // a window that would reach into a fitting starts (ends) at it instead, unless that is a cut end's
                    if (s0 < lo && !cutA) s0 = lo;
                    if (s1 > hi && !cutB) s1 = hi;
                    if (s0 < lo - 1e-9 || s1 > hi + 1e-9 || s1 - s0 < 0.3) { No("guard"); continue; }
                    int j0 = Array.BinarySearch(cum, s0), j1 = Array.BinarySearch(cum, s1);
                    if (j0 < 0) j0 = ~j0;
                    if (j1 < 0) j1 = ~j1;
                    j0 = Math.Max(fa, Math.Min(j0, P.Count - 3));
                    j1 = Math.Max(j0 + 2, Math.Min(j1, fb));
                    if (j0 < 1 || j1 > P.Count - 2) { No("guard"); continue; }
                    V2 a = P[j0], b = P[j1], ta = P[j0 + 1] - P[j0 - 1], tb = P[j1 + 1] - P[j1 - 1];
                    // at a fitting the heading is the fitting's: out of (into) a plug along its run under the art, along a junction arm's or a plate's straight bit
                    if (j0 <= fa + 1 && machA) ta = P[j0] - P[Math.Max(0, j0 - 2)];
                    else if (cum[j0] <= cum[fa] + FitStraight + 0.05) ta = P[j0] - P[fa];
                    if (j1 >= fb - 1 && machB) tb = P[Math.Min(P.Count - 1, j1 + 2)] - P[j1];
                    else if (cum[j1] >= cum[fb] - FitStraight - 0.05) tb = P[fb] - P[j1];
                    if (ta.Len < 1e-9 || tb.Len < 1e-9) continue;
                    double ha = Math.Atan2(ta.Z, ta.X), hb = Math.Atan2(tb.Z, tb.X), old = cum[j1] - cum[j0];
                    // never a whole ring where there was none: the round bend turns about as far as the old one did
                    double turnCap = Math.Max(SmoothTurnMin, CordShapeAudit.TotalTurn(P, j0, j1) + SmoothTurnSpare);
                    int oldX = CrossingsOf(P, j0, j1);
                    foreach (double rad in SmoothRadii)
                        foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(a, ha, b, hb, rad))
                        {
                            // no arc of it comes round near a whole ring (the round loop the judge read as a "perfect circle")
                            if (dp.Turning > turnCap || Math.Max(dp.T, Math.Max(dp.Q, dp.Word >= 4 ? dp.P : 0)) > SmoothArcMax || dp.Len > old + 5.0) { No("turn/len"); continue; }
                            List<V2> arc = CordShape.Dubins.Sample(a, ha, dp, 0.05);
                            if (arc.Count == 0 || !arc.All(clear)) { No("ground"); continue; }
                            if (!arc.All(by.Near)) { No("stray"); continue; }
                            var Q = new List<V2>(P.Count + arc.Count);
                            for (int k = 0; k <= j0; k++) Q.Add(P[k]);
                            Q.AddRange(arc);
                            for (int k = j1 + 1; k < P.Count; k++) Q.Add(P[k]);
                            if (CrossingsOf(Q, j0, j0 + arc.Count) > oldX) { No("cross"); continue; }
                            int nb2 = CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, Q);
                            if (nb2 >= bad) { No("still" + nb2); continue; }
                            if (CordShapeAudit.LongestRod(Q, out _) >= Math.Max(rodNow, CordShapeAudit.RodLen)) { No("rod"); continue; }
                            double cost = nb2 * 10 + Math.Abs(dp.Len - old) * 0.3 + dp.Turning * 0.05;
                            if (cost < bestCost) { best = Q; bestCost = cost; bestBad = nb2; }
                        }
                }
                if (why != null) HopWhy("smooth " + piece.EndA + "|" + piece.EndB + " at " + worst.Value.Apex.X.ToString("0.00") + "," + worst.Value.Apex.Z.ToString("0.00") + " S " + S.ToString("0.00") + "/" + L.ToString("0.00")
                                        + (best != null ? " -> " + bestBad : " none") + " " + string.Join(" ", why.Select(kv => kv.Key + ":" + kv.Value)));
                if (best == null) break;
                P = best;
                bad = bestBad;
            }
            return P;
        }

        /// <summary>Each end of a strand plugged into a strip socket leaves its plug as the owner said (2026-11-08, round 2): straight for a stiff length, then a natural bend, a tied
        /// strain-relief loop, or a tight bend only where a wall or object forces it (<see cref="CordPlugExit"/>). Ties come back as arcs along the new strand, each with its tie band
        /// decal on the piece.</summary>
        private static List<V2> PlugExits(CordWorld w, CordGraph g, CordEdge e, LaidPiece piece, List<V2> P, BuildOptions opt, bool doA, bool doB, out List<CordTie> ties)
        {
            ties = null;
            if (P == null || P.Count < 6) return P;
            CordPlugExit.Site siteA = doA ? PlugSite(w, g, e, true, P, opt) : null, siteB = doB ? PlugSite(w, g, e, false, P, opt) : null;
            if (siteA == null && siteB == null) return P;
            double L = Geo.Length(P);
            foreach (bool atA in new[] { true, false })
            {
                CordPlugExit.Site site = atA ? siteA : siteB;
                if (site == null) continue;
                List<V2> q = atA ? new List<V2>(P) : Enumerable.Reverse(P).ToList();
                if (V2.Dist(q[0], site.Tip) > 0.12) continue;
                // a short cord plugged in at both ends: each end has its own half to lay again (a join up to the middle; Lay is handed JoinRest more
                // so a join at the middle still has old cord past it, and the two ends' new lays never overlap)
                double maxJ = siteA != null && siteB != null ? Math.Min(L, L / 2 + CordPlugExit.JoinRest) : L;
                List<V2> head = new List<V2>(), keep = new List<V2>();
                double s = 0;
                for (int i = 0; i < q.Count; i++) { if (i > 0) s += V2.Dist(q[i], q[i - 1]); if (s <= maxJ || head.Count < 3) head.Add(q[i]); else keep.Add(q[i]); }
                List<V2> laid = CordPlugExit.Lay(head, site, out CordTie? tie, out CordPlugExit.Kind _);
                if (ReferenceEquals(laid, head)) continue;
                var nq = new List<V2>(laid);
                nq.AddRange(keep);
                double nL = Geo.Length(nq);
                if (atA)
                {
                    // the other end's ties were measured from this end: shift them by the change in length
                    if (ties != null) for (int k = 0; k < ties.Count; k++) { CordTie t = ties[k]; double d = nL - L; t.S0 += d; t.S1 += d; ties[k] = t; }
                    P = nq;
                }
                else
                {
                    nq.Reverse();
                    P = nq;
                    if (tie.HasValue) { CordTie t = tie.Value; double s0 = nL - t.S1, s1 = nL - t.S0; t.S0 = s0; t.S1 = s1; tie = t; }
                }
                L = nL;
                if (tie.HasValue)
                {
                    (ties = ties ?? new List<CordTie>()).Add(tie.Value);
                    piece.Decals.Add(new CordDecal(DecalKind.CableTie, tie.Value.At, tie.Value.Angle, CableTieScale));
                }
            }
            return P;
        }

        /// <summary>The tie band's scale, cells: a band round a doubled cord (owner: "small closed loop with a tie band").</summary>
        public const double CableTieScale = 0.16;

        // Read once per process; disabled logging adds no per-strand diagnostic allocations.
        private static readonly bool FinalKinkLog = Environment.GetEnvironmentVariable("GSS_R4_KINKLOG") == "1";
        [ThreadStatic] private static List<V2> finalRepairBoxes;
        [ThreadStatic] private static List<MachineInfo> finalRepairOwn;

        private static List<V2> FinalCurvature(CordWorld w, CordGraph g, CordEdge e, List<V2> P, List<CordTie> ties, string key,
                                               int strand = 0, bool endA = true, bool endB = true, int section = -1, bool allowRepair = true)
        {
            CordNode na = g.Nodes[e.A], nb = g.Nodes[e.B];
            // The whole cut-end strand keeps its authored straight run or limp curl.
            bool cut = (endA && na.Type == NodeType.Terminal && !na.Seam)
                || (endB && nb.Type == NodeType.Terminal && !nb.Seam);
            bool repair = allowRepair && !cut && CordShape.HasCurvatureFaults(P, ties);
            if (FinalKinkLog)
                return KeepIfNoNewBend(w, na, nb, P, TraceFinalCurvature(w, g, e, P, ties, key, strand, section, cut, repair, allowRepair));
            return repair ? KeepIfNoNewBend(w, na, nb, P, RepairFinalCurvature(w, g, e, P, ties, null)) : P;
        }

        /// <summary>A curvature repair is kept only when the bend bar (CordShapeAudit) counts no more on it than on the strand it replaces (blind cycle 1: the
        /// repair laid an S-hook into a junction-to-generator lead that had none).</summary>
        private static List<V2> KeepIfNoNewBend(CordWorld w, CordNode na, CordNode nb, List<V2> before, List<V2> after)
        {
            if (ReferenceEquals(before, after) || after == null) return before;
            string ea = na.OracleName + ":" + na.Cell.X + "," + na.Cell.Z, eb = nb.OracleName + ":" + nb.Cell.X + "," + nb.Cell.Z;
            return CordShapeAudit.Unforced(w, ea, eb, after) > CordShapeAudit.Unforced(w, ea, eb, before) ? before : after;
        }

        private static List<V2> TraceFinalCurvature(CordWorld w, CordGraph g, CordEdge e, List<V2> P, List<CordTie> ties,
                                                    string key, int strand, int section, bool cut, bool repair, bool allowRepair)
        {
            // Measure without tie exclusions too: a protected fault must explain its skip.
            string faults = CordShape.CurvatureFaultSummary(P);
            if (faults.Length == 0) return repair ? RepairFinalCurvature(w, g, e, P, ties, null) : P;
            var log = new StringBuilder("GSS_R4_KINKLOG key=").Append(key).Append(" strand=").Append(strand);
            if (section >= 0) log.Append(" section=").Append(section);
            log.Append(" faults=[").Append(faults).Append(']');
            List<V2> result = P;
            if (!allowRepair) log.Append(" | skip=fallback/repair-disabled; no windows tried");
            else if (cut) log.Append(" | skip=cut-end-authored; no windows tried");
            else if (!repair) log.Append(" | skip=cheap-bound; no windows tried");
            else if (CordShape.CurvatureFaults(P, ties).Count == 0)
                log.Append(" | skip=protected-tie; no windows tried");
            else
                result = RepairFinalCurvature(w, g, e, P, ties, msg => log.Append(" | ").Append(msg));
            string remaining = CordShape.CurvatureFaultSummary(result);
            Console.Error.WriteLine(log.Append(" | remaining=[")
                .Append(remaining.Length == 0 ? "none" : remaining).Append(']').ToString());
            return result;
        }

        private static List<V2> RepairFinalCurvature(CordWorld w, CordGraph g, CordEdge e, List<V2> P, List<CordTie> ties,
                                                     Action<string> diagnostic)
        {
            List<V2> boxes = OtherBoxes(g, e, finalRepairBoxes ?? (finalRepairBoxes = new List<V2>()));
            Func<V2, bool> boxClear = CordShape.ExistingFittingClearance(P, boxes, BoxKeepOff);
            List<MachineInfo> own = finalRepairOwn ?? (finalRepairOwn = new List<MachineInfo>(2));
            own.Clear();
            CordNode na = g.Nodes[e.A], nb = g.Nodes[e.B];
            if (na.IsMachine && na.Machine != null) own.Add(na.Machine);
            if (nb.IsMachine && nb.Machine != null) own.Add(nb.Machine);
            Action<string> trace = null;
            Action<string> sink = HopWhy;
            if (sink != null || diagnostic != null)
                trace = msg =>
                {
                    sink?.Invoke("repair " + g.Nodes[e.A].OracleName + ":" + g.Nodes[e.A].Cell
                        + "|" + g.Nodes[e.B].OracleName + ":" + g.Nodes[e.B].Cell + " " + msg);
                    diagnostic?.Invoke(msg);
                };
            bool slideA = na.IsMachine && na.Machine != null
                && (g.Slides(na.Machine) || CordGraph.BaseLampApproach(na.Machine));
            bool slideB = nb.IsMachine && nb.Machine != null
                && (g.Slides(nb.Machine) || CordGraph.BaseLampApproach(nb.Machine));
            Func<List<V2>, bool> approachClear = null;
            Func<List<V2>, double[], double, (double Lo, double Hi)> approachBounds = null;
            if (slideA || slideB)
            {
                approachClear = q => (!slideA || SlideApproachUnchanged(P, q, na.Machine, true))
                    && (!slideB || SlideApproachUnchanged(P, q, nb.Machine, false));
                approachBounds = (q, cum, s) =>
                {
                    double lo = 0, hi = cum[q.Count - 1];
                    if (slideA) SlideApproachBounds(q, cum, na.Machine, true, s, ref lo, ref hi);
                    if (slideB) SlideApproachBounds(q, cum, nb.Machine, false, s, ref lo, ref hi);
                    return (lo, hi);
                };
            }
            // Cut-end strands were excluded before constructing the clearance policy.
            return CordShape.RepairCurvature(w, P, ties, boxClear, own, trace,
                faultsReady: true, approachClear: approachClear, approachBounds: approachBounds);
        }

        // CordSlideUnderChecks measures this much outside the footprint, starting
        // at the last outside vertex. Include its complete measurement segments.
        private const double SlideApproachLook = 0.12;

        // A diving section without this machine end has no approach to protect.
        private static bool ReadSlideApproach(List<V2> q, MachineInfo m, bool atStart, out int outside, out int back)
        {
            outside = back = -1;
            if (q.Count < 2) return false;
            bool Inside(V2 p) => p.X >= m.X0 && p.X <= m.X0 + m.W
                && p.Z >= m.Z0 && p.Z <= m.Z0 + m.H;
            int step = atStart ? 1 : -1, i = atStart ? 0 : q.Count - 1;
            if (!Inside(q[i])) return false;
            while (i >= 0 && i < q.Count && Inside(q[i])) i += step;
            if (i < 0 || i >= q.Count) return false;
            outside = back = i;
            double run = 0;
            double look = CordGraph.BaseLampApproach(m) ? 0.3 : SlideApproachLook;
            while (back + step >= 0 && back + step < q.Count && run < look)
            {
                run += V2.Dist(q[back], q[back + step]);
                back += step;
            }
            return (q[outside] - q[back]).Len > 1e-9;
        }

        private static bool SlideApproachUnchanged(List<V2> original, List<V2> candidate, MachineInfo m, bool atStart)
        {
            if (!ReadSlideApproach(original, m, atStart, out int i, out int j)) return true;
            if (!ReadSlideApproach(candidate, m, atStart, out int ni, out int nj)) return false;
            V2 run = original[i] - original[j], nextRun = candidate[ni] - candidate[nj];
            double cos = (run.X * nextRun.X + run.Z * nextRun.Z) / (run.Len * nextRun.Len);
            return V2.Dist(original[i], candidate[ni]) <= 0.01
                && V2.Dist(SlideCrossing(original, m, atStart, i), SlideCrossing(candidate, m, atStart, ni)) <= 0.01
                && cos >= Math.Cos(2 * Math.PI / 180);
        }

        // Keep the measured outside run and its footprint-crossing segment verbatim.
        // A window may stop at either boundary, including on the hidden centroid side.
        private static void SlideApproachBounds(List<V2> q, double[] cum, MachineInfo m, bool atStart,
                                                 double s, ref double lo, ref double hi)
        {
            if (!ReadSlideApproach(q, m, atStart, out int outside, out int back)) return;
            int inside = outside + (atStart ? -1 : 1);
            double a = cum[Math.Min(back, inside)], b = cum[Math.Max(back, inside)];
            if (s <= a) hi = Math.Min(hi, a);
            else if (s >= b) lo = Math.Max(lo, b);
            else { lo = s; hi = s; }
        }

        // Intersect the last outside-to-inside segment with the closed footprint.
        private static V2 SlideCrossing(List<V2> q, MachineInfo m, bool atStart, int outside)
        {
            V2 a = q[outside], d = q[outside + (atStart ? -1 : 1)] - a;
            double t = 0;
            if (a.X < m.X0) t = Math.Max(t, (m.X0 - a.X) / d.X);
            else if (a.X > m.X0 + m.W) t = Math.Max(t, (m.X0 + m.W - a.X) / d.X);
            if (a.Z < m.Z0) t = Math.Max(t, (m.Z0 - a.Z) / d.Z);
            else if (a.Z > m.Z0 + m.H) t = Math.Max(t, (m.Z0 + m.H - a.Z) / d.Z);
            return a + d * Math.Max(0, Math.Min(1, t));
        }

        /// <summary>One socket end's boot pose. Only a short socket-to-socket edge between different strips may turn both
        /// plugs sideways toward each other; true means this end uses that right-angle pose. All other poses are unchanged.</summary>
        private static bool StripSocketPose(CordGraph g, CordEdge e, bool atA, BuildOptions opt,
                                             StripPose sp, Cell arm, int socket, out V2 tip, out V2 outward)
        {
            tip = sp.PlugTip(arm, socket);
            outward = sp.PlugOut(arm);
            if (e.A == e.B) return false;
            CordNode here = g.Nodes[atA ? e.A : e.B], far = g.Nodes[atA ? e.B : e.A];
            // a run that goes into water, a machine or a wall in the strip's own cell: the plug's boot points at that face and the cord
            // runs straight from it (a plug seen from above turns any way). It pointed along the strip, and half a cell of cord could not
            // leave it straight and still turn into the face: random world 48, a strip at the water's edge
            if (here.Type == NodeType.Junction && far.IsStub && far.Cell == here.Cell && far.Into.Len > 0.5 && opt.PileFor(here.Cell) == PileArt.Strips)
            {
                V2 so = sp.SocketAt(socket);
                if (Dot(far.Face - so, far.Into) > PlugTopReach)
                {
                    outward = far.Into;
                    tip = so + far.Into * PlugTopReach;
                    return true;
                }
                return false;
            }
            if (e.Knots.Count != 0) return false;
            if (here.Type != NodeType.Junction || far.Type != NodeType.Junction || here.Cell == far.Cell
                || opt.PileFor(here.Cell) != PileArt.Strips || opt.PileFor(far.Cell) != PileArt.Strips) return false;
            // A socket tip is less than 0.81 cell from its node, including the wall stand-back.
            // Reject distant edges before posing or allocating the other end.
            if (Math.Abs(far.Pos.X - here.Pos.X) > 3.3 || Math.Abs(far.Pos.Z - here.Pos.Z) > 3.3) return false;
            StripPose other = PoseStrip(g, atA ? e.B : e.A, opt.Seed);
            V2 ad = ArmDir(g, e, !atA);
            var otherArm = new Cell((int)ad.X, (int)ad.Z);
            int otherSocket = StripSocketFor(g, atA ? e.B : e.A, e, !atA, other);
            if (otherSocket < 0) return false;
            V2 otherOut = other.PlugOut(otherArm);
            V2 delta = other.PlugTip(otherArm, otherSocket) - tip;
            double gap = delta.Len;
            if (gap < 1e-6 || gap >= 1.6) return false;
            V2 toward = delta * (1 / gap);
            double facing = outward.X * toward.X + outward.Z * toward.Z;
            double otherFacing = -(otherOut.X * toward.X + otherOut.Z * toward.Z);
            // Both boots must be transverse: never turn plugs already facing along the connection.
            if (Math.Abs(facing) > 0.5 || Math.Abs(otherFacing) > 0.5) return false;
            V2 turned = outward.Perp, otherTurned = otherOut.Perp;
            if (turned.X * toward.X + turned.Z * toward.Z < 0) turned = -turned;
            if (otherTurned.X * toward.X + otherTurned.Z * toward.Z > 0) otherTurned = -otherTurned;
            V2 newTip = sp.SocketAt(socket) + turned * PlugTopReach;
            V2 otherTip = other.SocketAt(otherSocket) + otherTurned * PlugTopReach;
            V2 run = otherTip - newTip;
            // Turning the boots must leave a real gap with both exits facing into it.
            if (run.Len < 0.1 || turned.X * run.X + turned.Z * run.Z <= 0
                || otherTurned.X * run.X + otherTurned.Z * run.Z >= 0) return false;
            tip = newTip;
            outward = turned;
            return true;
        }

        /// <summary>A strip socket's plug and what stands round it, for <see cref="CordPlugExit"/>; null for an end that is not one.</summary>
        private static CordPlugExit.Site PlugSite(CordWorld w, CordGraph g, CordEdge e, bool atA, List<V2> P, BuildOptions opt)
        {
            VId v = atA ? e.A : e.B;
            CordNode nd = g.Nodes[v];
            if (nd.Type != NodeType.Junction || opt.PileFor(nd.Cell) != PileArt.Strips) return null;
            StripPose sp = PoseStrip(g, v, opt.Seed);
            V2 ad = ArmDir(g, e, atA);
            var arm = new Cell((int)ad.X, (int)ad.Z);
            int socket = StripSocketFor(g, v, e, atA, sp);
            if (socket < 0) return null;
            StripSocketPose(g, e, atA, opt, sp, arm, socket, out V2 tip, out V2 u);
            var site = new CordPlugExit.Site { Tip = tip, Out = u };
            foreach (var end in IncidentEnds(g, v))
            {
                int k = StripSocketFor(g, v, end.Edge, end.AtA, sp);
                if (k < 0 || k == socket) continue;
                V2 d = ArmDir(g, end.Edge, end.AtA);
                var a = new Cell((int)d.X, (int)d.Z);
                V2 hd = sp.At(StripHeads[k], StripHeadZ);
                site.Neighbours.Add(new[] { hd, sp.PlugTip(a, k) + sp.PlugOut(a) * 0.25 });
            }
            // the strip's own body, read off PowerStrip.png (256x128): the bar x 12..232, y 56..100, so its middle at canvas widths
            // (StripBarX, StripBarZ) and half StripBarHalfAlong x StripBarHalfAcross. A plug's centre stands only PlugHeadCentre plug widths
            // off its socket, so a looser box (the old +-0.11 across about the canvas centre) swallowed the first stiff length of every
            // exit and left the raw heap's hairpin at the plug (lab4 Modern, junction 210,102).
            V2 body = sp.At(StripBarX, StripBarZ);
            bool InBody(V2 q, double m)
            {
                V2 d = q - body;
                double al = d.X * sp.Along.X + d.Z * sp.Along.Z, si = d.X * sp.Side.X + d.Z * sp.Side.Z;
                return Math.Abs(al) <= StripBarHalfAlong * JunctionStripScale + m && Math.Abs(si) <= StripBarHalfAcross * JunctionStripScale + m;
            }
            Func<V2, bool> arrive = ArriveClear(w, P, tip, null);
            List<V2> boxes = OtherBoxes(g, e);
            site.Clear = q => V2.Dist(q, tip) < 0.05 || (arrive(q) && !InBody(q, 0.03) && !boxes.Any(bx => V2.Dist(q, bx) < BoxKeepOff));
            var near = w.Machines.Where(m => m.X0 <= tip.X + 4 && m.X0 + m.W >= tip.X - 4 && m.Z0 <= tip.Z + 4 && m.Z0 + m.H >= tip.Z - 4).ToList();
            site.WallDist = q =>
            {
                double d = w.Clearance(q);
                foreach (MachineInfo m in near) d = Math.Min(d, CordShapeAudit.RectDist(m.X0, m.Z0, m.W, m.H, q));
                return d;
            };
            return site;
        }

        /// <summary>The junctions, strips, heaps, cut ends and plates near a cord that are not its own ends: a cord laid again whole or round a bend keeps <see cref="BoxKeepOff"/> off
        /// them, so it never runs over a box or lays its body under another cord's end there (pile look rule 2).</summary>
        private static List<V2> OtherBoxes(CordGraph g, CordEdge e, List<V2> into = null)
        {
            List<V2> o = into ?? new List<V2>();
            o.Clear();
            foreach (KeyValuePair<VId, CordNode> kv in NearNodes(g, e))
            {
                CordNode nd = kv.Value;
                if (nd.Type == NodeType.Tangle && nd.Cells != null) foreach (Cell c in nd.Cells) o.Add(c.Centre);
                else o.Add(nd.Pos);
            }
            return o;
        }

        /// <summary>The nodes (<see cref="CordGraph.NodesNear"/>) within <see cref="NearReach"/> of an edge's own chain of cells, its two ends left out. Read off the graph alone, so the
        /// edge's key carries them (<see cref="PlanEdges"/>).</summary>
        internal static List<KeyValuePair<VId, CordNode>> NearNodes(CordGraph g, CordEdge e)
        {
            int x0 = int.MaxValue, z0 = int.MaxValue, x1 = int.MinValue, z1 = int.MinValue;
            foreach (VId v in e.Chain())
            {
                Cell c = g.Nodes.TryGetValue(v, out CordNode nd) ? nd.Cell : v.A;
                x0 = Math.Min(x0, c.X); z0 = Math.Min(z0, c.Z); x1 = Math.Max(x1, c.X); z1 = Math.Max(z1, c.Z);
            }
            return g.NodesNear(x0 - NearReach, z0 - NearReach, x1 + NearReach, z1 + NearReach).Where(kv => !kv.Key.Equals(e.A) && !kv.Key.Equals(e.B)).ToList();
        }

        /// <summary>A standing lamp's art stands a cell tall: the cell above its footprint is under the art, so a cord laid there reads as going in at the lamp's foot
        /// and out at its top (blind judge p18b, Modern_t11).</summary>
        internal static bool UnderLampArt(MachineInfo m, Cell c) => m.Kind == MachineKind.Lamp && c.X >= m.X0 && c.X < m.X0 + m.W && c.Z == m.Z0 + m.H;

        /// <summary>How many times the stretch Q[i0..i1] crosses the rest of the strand or itself; neighbouring segments are left out.</summary>
        internal static int CrossingsOf(List<V2> Q, int i0, int i1)
        {
            i0 = Math.Max(0, i0); i1 = Math.Min(Q.Count - 1, i1);
            if (i1 - i0 < 1) return 0;
            double x0 = double.MaxValue, z0 = double.MaxValue, x1 = double.MinValue, z1 = double.MinValue;
            for (int i = i0; i <= i1; i++) { x0 = Math.Min(x0, Q[i].X); z0 = Math.Min(z0, Q[i].Z); x1 = Math.Max(x1, Q[i].X); z1 = Math.Max(z1, Q[i].Z); }
            int n = 0;
            for (int j = 0; j < Q.Count - 1; j++)
            {
                V2 c = Q[j], d = Q[j + 1];
                if (Math.Max(c.X, d.X) < x0 || Math.Min(c.X, d.X) > x1 || Math.Max(c.Z, d.Z) < z0 || Math.Min(c.Z, d.Z) > z1) continue;
                for (int i = i0; i < i1; i++)
                {
                    if (Math.Abs(i - j) < 3 || (j >= i0 && j < i1 && j < i)) continue;   // a pair inside the stretch is counted once
                    if (SegCross(Q[i], Q[i + 1], c, d)) n++;
                }
            }
            return n;
        }

        private static bool SegCross(V2 a, V2 b, V2 c, V2 d)
        {
            double rx = b.X - a.X, rz = b.Z - a.Z, sx = d.X - c.X, sz = d.Z - c.Z, den = rx * sz - rz * sx;
            if (Math.Abs(den) < 1e-12) return false;
            double t = ((c.X - a.X) * sz - (c.Z - a.Z) * sx) / den, u = ((c.X - a.X) * rz - (c.Z - a.Z) * rx) / den;
            return t >= 0 && t < 1 && u >= 0 && u < 1;
        }

        /// <summary>Points of a strand bucketed on a grid, to ask whether a point lies within a reach of any of them.</summary>
        private sealed class PtGrid
        {
            private readonly Dictionary<long, List<V2>> cells = new Dictionary<long, List<V2>>();
            private readonly double r, r2;
            private static long K(int x, int z) => ((long)x << 32) ^ (uint)z;
            internal PtGrid(List<V2> pts, double reach)
            {
                r = reach; r2 = reach * reach;
                foreach (V2 p in pts)
                {
                    long k = K((int)Math.Floor(p.X / r), (int)Math.Floor(p.Z / r));
                    if (!cells.TryGetValue(k, out List<V2> l)) cells[k] = l = new List<V2>();
                    l.Add(p);
                }
            }
            internal bool Near(V2 q)
            {
                int cx = (int)Math.Floor(q.X / r), cz = (int)Math.Floor(q.Z / r);
                for (int dx = -1; dx <= 1; dx++)
                    for (int dz = -1; dz <= 1; dz++)
                        if (cells.TryGetValue(K(cx + dx, cz + dz), out List<V2> l))
                            foreach (V2 p in l) { double ex = p.X - q.X, ez = p.Z - q.Z; if (ex * ex + ez * ez <= r2) return true; }
                return false;
            }
        }

        /// <summary>How far (cells) a re-laid bend may stray from the cord it replaces.</summary>
        private const double SmoothStray = 0.8;
        /// <summary>A re-laid bend turns no further than the stretch it replaces did plus <see cref="SmoothTurnSpare"/>, and may always turn <see cref="SmoothTurnMin"/> (a round U).</summary>
        private const double SmoothTurnMin = 1.3 * Math.PI, SmoothTurnSpare = 0.45 * Math.PI;
        /// <summary>The furthest one arc of a re-laid bend may come round, radians: a U and a little, never most of a ring.</summary>
        private const double SmoothArcMax = 1.3 * Math.PI;
        /// <summary><see cref="SmoothBends"/>' radii (cells): the bar's own (a quarter turn in a whole cell is 0.64) and wider.</summary>
        private static readonly double[] SmoothRadii = { 0.66, HeapTurnR, 0.85, 1.0 };

        /// <summary>How far round an edge's chain of cells its re-lay looks for other boxes, cells.</summary>
        private const int NearReach = 4;

        /// <summary>How far a re-laid cord keeps off another junction box's middle, cells (a box's art is about 0.9 across).</summary>
        internal const double BoxKeepOff = 0.55;

        private const int SmoothRounds = 6;
        /// <summary>The shortest planned cut lead <see cref="CordShape.Fair"/> fairs: on a one-cell hop to a cut end it cuts the slack away and leaves an S at the box.</summary>
        private const double CutFairMinPath = 2.0;
        /// <summary>The planned paths whose lead is laid from its own draw (<see cref="CordSlacken.Slacken"/>'s vary): from the owner's 3-cell exemption to the
        /// length past which the sprawl's own excursions part (blind cycle 1: 6-cell runs already kept 0.46 cell apart; varying them too drew twins).</summary>
        private const double VaryMinPath = 2.5, VaryMaxPath = 5.5;
        /// <summary><see cref="HopWhole"/>'s second pass: the most a hop may turn when it must come round (a ring and a bit), at no tighter a radius than this.</summary>
        private const double HopLoopTurn = 2.4 * Math.PI, HopLoopR = 0.6;
        /// <summary>The straight bit a fitted end keeps (cells): a junction arm's or a plug's, the shortest an end is laid with.</summary>
        private const double FitStraight = 0.15;
        /// <summary>How much cord before and after a bend <see cref="SmoothBends"/> lays again, cells, in the order tried.</summary>
        private static readonly (double, double)[] SmoothWindows = { (0.5, 0.5), (0.8, 0.8), (0.6, 1.1), (1.1, 0.6), (1.2, 1.2), (1.7, 1.7), (1.2, 2.2), (2.2, 1.2), (2.2, 2.2), (2.8, 2.8) };

        /// <summary>The longest planned path (cells) <see cref="HopWhole"/> may lay again.</summary>
        public const double HopMaxPath = 4.5;

        private struct HopEnd
        {
            public V2 T, Arrive;
            public double Straight;
            public Func<V2, bool> Clear;
        }

        /// <summary>Fit a device lead from fitting geometry, discarding the old
        /// machine approach completely. The machine pose faces its art base from
        /// the other end's side; its entire tail is straight. Accept only one
        /// gentle turn on clear ground. Null keeps the ordinary routed lay.</summary>
        private static List<V2> PinnedDeviceCurve(CordWorld w, CordGraph g, CordEdge e, List<V2> P, BuildOptions opt)
        {
            CordNode na = g.Nodes[e.A], nb = g.Nodes[e.B];
            if (!DeviceLead(na, nb) || e.Knots.Count != 0 || P.Count < 4) return null;
            MachineInfo ma = na.IsMachine ? na.Machine : null, mb = nb.IsMachine ? nb.Machine : null;
            CordPlugExit.Site siteA = PlugSite(w, g, e, true, P, opt);
            CordPlugExit.Site siteB = PlugSite(w, g, e, false, P, opt);

            bool Pose(bool first, out V2 point, out V2 direction, out double lead)
            {
                MachineInfo m = first ? ma : mb;
                point = first ? P[0] : P[P.Count - 1];
                direction = default(V2);
                lead = 0;
                if (m != null)
                {
                    if (m.Foot || m.HasHome || !m.Contains(ArtTarget(m).Floor)) return false;
                    // other machines keep their own arrival and the plug angle the audit reads (plug row)
                    if (!CordGraph.BaseLampApproach(m)) return false;
                    MachineInfo other = first ? mb : ma;
                    V2 from = other != null ? ArtTarget(other)
                        : first ? P[P.Count - 1] : P[0];
                    V2 c = ArtTarget(m);
                    if (V2.Dist(from, c) < 1e-6 || m.Contains(from.Floor)) return false;
                    // Use the same base-directed entry as the ordinary lay.
                    bool baseLamp = CordGraph.BaseLampApproach(m);
                    point = baseLamp ? LampEntryOnFloor(w, m, from) : ArtEntry(m, from, 0.02);
                    V2 into = baseLamp
                        ? CordGraph.SlideArrive(m, point, IntoMachine(m, point))
                        : (c - point).Norm();
                    direction = first ? -into : into;
                    if (baseLamp) lead = 0.02;
                    return direction.Len > 0.5;
                }
                if (!EndPose(w, g, e, first, P, 0, 1, opt,
                    out V2 target, out V2 arrive, out double straight, out _, out int swing)
                    || swing != 0 || V2.Dist(target, point) > 0.03) return false;
                point = target;
                direction = (first ? -arrive : arrive).Norm();
                CordPlugExit.Site site = first ? siteA : siteB;
                // Keep a numerical margin beyond the boot's required 0.3 cell.
                double boot = CordGraph.BaseLampApproach(ma) || CordGraph.BaseLampApproach(mb) ? 0.305 : 0.32;
                lead = site != null ? Math.Max(boot, straight) : straight;
                return direction.Len > 0.5;
            }

            if (!Pose(true, out V2 a, out V2 ua, out double sa)
                || !Pose(false, out V2 b, out V2 ub, out double sb)) return null;
            V2 ea = a + ua * sa, eb = b - ub * sb;
            double gap = V2.Dist(a, b);
            if (gap < 0.05) return null;
            double ha = Math.Atan2(ua.Z, ua.X), hb = Math.Atan2(ub.Z, ub.X);
            List<V2> boxes = OtherBoxes(g, e);
            var doors = new HashSet<Cell>();
            foreach (V2 q in P) if (w.IsDoor(q.Floor)) doors.Add(q.Floor);

            bool Same(MachineInfo x, MachineInfo y) => y != null
                && x.X0 == y.X0 && x.Z0 == y.Z0 && x.W == y.W && x.H == y.H;
            bool OwnCell(V2 q) => (ma != null && ma.Contains(q.Floor))
                || (mb != null && mb.Contains(q.Floor));
            V2 tailA = a, tailB = b;
            bool OnLampTail(MachineInfo m, V2 entry, V2 q)
            {
                if (!CordGraph.BaseLampApproach(m)
                    || q.X < m.X0 || q.X > m.X0 + m.W
                    || q.Z < m.Z0 || q.Z > m.Z0 + m.H) return true;
                V2 c = ArtTarget(m), axis = entry - c, offset = q - c;
                double length = axis.Len;
                if (length < 1e-9) return offset.Len <= 1e-8;
                double along = (offset.X * axis.X + offset.Z * axis.Z) / length;
                double across = Math.Abs(offset.X * axis.Z - offset.Z * axis.X) / length;
                return across <= 1e-8 && along >= -1e-8 && along <= length + 1e-8
                    && q.Z <= c.Z + 0.12;
            }
            bool Clear(V2 q)
            {
                Cell c = q.Floor;
                bool own = OwnCell(q);
                if (!OnLampTail(ma, tailA, q) || !OnLampTail(mb, tailB, q)) return false;
                // No exemption for a blocked cell, even on a machine tail.
                // Devices needing an under-building exemption use ordinary lay.
                if (!w.IsWalkable(c) || (!own && w.IsFurniture(c))) return false;
                if (w.IsDoor(c) && !doors.Contains(c)) return false;
                foreach (MachineInfo m in w.Machines)
                {
                    if (UnderLampArt(m, c)) return false;
                    if (!Same(m, ma) && !Same(m, mb) && m.Contains(c)) return false;
                }
                foreach (V2 box in boxes) if (V2.Dist(q, box) < BoxKeepOff) return false;
                if (!own && ((siteA != null && !siteA.Clear(q)) || (siteB != null && !siteB.Clear(q)))) return false;
                foreach (CordPlugExit.Site site in new[] { siteA, siteB })
                    if (site != null)
                        foreach (V2[] neighbour in site.Neighbours)
                            if (CordPlugExit.SegDist(q, neighbour[0], neighbour[1]) < CordPlugExit.NbClear) return false;
                return true;
            }
            bool Clearance(V2 q, double margin) => OwnCell(q) || w.Clearance(q) >= LayParams.RC + margin;

            // A south arrival may remain radial through the bottom edge.
            // Side arrivals stay horizontal. Reserve only a short exterior
            // straight; the source boot retains its full stiff length.
            // Clear permits only the candidate's straight tail in the footprint.
            bool lampAtA = CordGraph.BaseLampApproach(ma) && mb == null;
            bool lampAtB = CordGraph.BaseLampApproach(mb) && ma == null;
            if (lampAtA || lampAtB)
            {
                MachineInfo lamp = lampAtA ? ma : mb;
                V2 source = lampAtA ? b : a;
                V2 outward = lampAtA ? -ub : ua;
                double lead = lampAtA ? sb : sa;
                V2 start = source + outward * lead, c = ArtTarget(lamp);
                V2 delta = c - start, normal = outward.Perp;
                double along = delta.X * outward.X + delta.Z * outward.Z;
                double signedAcross = delta.X * normal.X + delta.Z * normal.Z;
                double across = Math.Abs(signedAcross);
                V2 lateral = normal * (signedAcross < 0 ? -1 : 1);
                List<V2> bestLamp = null;
                double widest = 0, shortest = double.MaxValue;
                if (along > 0 && across > 1e-8)
                    for (int angleStep = 1; angleStep <= 400; angleStep++)
                    {
                        double angle = angleStep * Math.PI / 720;
                        double sn = Math.Sin(angle), cs = Math.Cos(angle);
                        double radius = (along * sn - across * cs) / (1 - cs);
                        if (radius < 0.12) continue;
                        double tail = (across - radius * (1 - cs)) / sn;
                        if (tail <= 0) continue;
                        V2 direction = (outward * cs + lateral * sn).Norm();
                        V2 entry = ArtEntry(lamp, c - direction, 0.02);
                        V2 arrival = CordGraph.SlideArrive(lamp, entry, IntoMachine(lamp, entry));
                        if (V2.Dist(arrival, direction) > 1e-8
                            || tail + 1e-9 < V2.Dist(entry, c) + 0.02) continue;
                        V2 contact = c - direction * tail;
                        if (lampAtA) tailA = entry;
                        else tailB = entry;

                        var Q = new List<V2> { source };
                        void AddLamp(V2 q)
                        {
                            if (V2.Dist(Q[Q.Count - 1], q) > 1e-8) Q.Add(q);
                        }
                        void LampLine(V2 to)
                        {
                            V2 from = Q[Q.Count - 1];
                            int steps = Math.Max(1, (int)Math.Ceiling(V2.Dist(from, to) / 0.0125));
                            for (int k = 1; k <= steps; k++)
                                AddLamp(from + (to - from) * (k / (double)steps));
                        }
                        LampLine(start);
                        int arcSteps = Math.Max(1, (int)Math.Ceiling(radius * angle / 0.0125));
                        for (int k = 1; k <= arcSteps; k++)
                        {
                            double t = angle * k / arcSteps;
                            AddLamp(start + outward * (radius * Math.Sin(t))
                                + lateral * (radius * (1 - Math.Cos(t))));
                        }
                        Q[Q.Count - 1] = contact;
                        LampLine(c);
                        if (lampAtA) Q.Reverse();
                        if (CrossingsOf(Q, 0, Q.Count - 1) > 0) continue;
                        bool clear = Clear(Q[0]);
                        for (int k = 0; k + 1 < Q.Count && clear; k++)
                            clear = Clear(Q[k + 1])
                                && CordShape.RepairSegmentClear(null, Q[k], Q[k + 1], Clear, Clearance);
                        if (!clear
                            || (siteA != null && !PinnedHeadClear(Q, true, siteA.Out))
                            || (siteB != null && !PinnedHeadClear(Q, false, siteB.Out))) continue;
                        double length = Geo.Length(Q);
                        if (radius > widest + 1e-9
                            || (Math.Abs(radius - widest) <= 1e-9 && length < shortest))
                        {
                            bestLamp = Q;
                            widest = radius;
                            shortest = length;
                        }
                    }
                if (bestLamp != null) return bestLamp;
            }
            tailA = a;
            tailB = b;

            // At HeapTurnR the heading turns at most about 80 degrees per cell.
            // Do not shrink the radius until a short lead can make a tight loop.
            foreach (double radius in new[] { 2.0, 1.5, 1.0, 0.85, HeapTurnR })
            {
                List<V2> best = null;
                double bestLength = double.MaxValue;
                foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(ea, ha, eb, hb, radius))
                {
                    if (dp.Word >= 4 || dp.Turning > 100 * Math.PI / 180
                        || dp.Len > 1.5 * gap + 0.5) continue;
                    // LSL/RSR turn one way. LSR/RSL qualify only when one
                    // of their arcs is absent, so there is no return bend.
                    if ((dp.Word == 1 || dp.Word == 2)
                        && dp.T > 1e-6 && dp.Q > 1e-6) continue;
                    List<V2> arc = CordShape.Dubins.Sample(ea, ha, dp, 0.0125);
                    if (arc.Count == 0 || V2.Dist(arc[arc.Count - 1], eb) > 1e-6) continue;
                    var Q = new List<V2> { ma != null ? ArtTarget(ma) : a };
                    void Add(V2 q)
                    {
                        if (V2.Dist(Q[Q.Count - 1], q) > 1e-8) Q.Add(q);
                    }
                    void Line(V2 to)
                    {
                        V2 start = Q[Q.Count - 1];
                        int ns = (int)Math.Ceiling(V2.Dist(start, to) / 0.0125);
                        for (int k = 1; k <= ns; k++) Add(start + (to - start) * (k / (double)ns));
                    }
                    Line(a);
                    Line(ea);
                    foreach (V2 q in arc) Add(q);
                    Q[Q.Count - 1] = eb;
                    Line(b);
                    if (mb != null) Line(ArtTarget(mb));
                    if (Q.Count < 2 || CrossingsOf(Q, 0, Q.Count - 1) > 0) continue;
                    bool clear = Clear(Q[0]);
                    // Validate the complete new strand, including both leads
                    // and the full straight machine tails.
                    for (int k = 0; k + 1 < Q.Count && clear; k++)
                        clear = Clear(Q[k + 1])
                            && CordShape.RepairSegmentClear(null, Q[k], Q[k + 1], Clear, Clearance);
                    if (!clear
                        || (siteA != null && !PinnedHeadClear(Q, true, siteA.Out))
                        || (siteB != null && !PinnedHeadClear(Q, false, siteB.Out))) continue;
                    double candidateLength = Geo.Length(Q);
                    if (candidateLength < bestLength) { best = Q; bestLength = candidateLength; }
                }
                if (best != null) return best;
            }
            return null;
        }

        private static bool PinnedHeadClear(List<V2> P, bool first, V2 axis)
        {
            axis = axis.Norm();
            V2 initial = default(V2), previous = default(V2);
            double s = 0, turn = 0, heading = 0;
            bool any = false;
            for (int k = 1; k < P.Count && s < 1.0; k++)
            {
                int i = first ? k - 1 : P.Count - k, j = first ? k : P.Count - k - 1;
                V2 d = P[j] - P[i];
                double len = d.Len;
                if (len < 1e-9) continue;
                d = d.Norm();
                if (!any) initial = d;
                else turn += Math.Abs(Math.Atan2(previous.X * d.Z - previous.Z * d.X,
                    previous.X * d.X + previous.Z * d.Z));
                if (s <= 0.3)
                    heading = Math.Abs(Math.Atan2(axis.X * d.Z - axis.Z * d.X,
                        axis.X * d.X + axis.Z * d.Z));
                if (initial.X * d.X + initial.Z * d.Z < 0 || turn > 100 * Math.PI / 180) return false;
                previous = d;
                any = true;
                s += len;
            }
            return any && initial.X * axis.X + initial.Z * axis.Z >= Math.Cos(5 * Math.PI / 180)
                && heading <= 25 * Math.PI / 180;
        }

        /// <summary>The fittings one end of an edge may take a whole-laid cord at (<see cref="EndPose"/>; a one-cell machine with no wall home on any open side). Empty when the end has no
        /// fitting or a strip's socket wants the cord swung round the strip first.</summary>
        private static List<HopEnd> HopEnds(CordWorld w, CordGraph g, CordEdge e, bool atA, List<V2> C, BuildOptions opt)
        {
            var o = new List<HopEnd>();
            CordNode nd = g.Nodes[atA ? e.A : e.B];
            if (!EndPose(w, g, e, atA, C, 0, 1, opt, out V2 target, out V2 arrive, out double straight, out _, out int swing) || swing != 0) return o;
            MachineInfo m = nd.IsMachine ? nd.Machine : null;
            o.Add(new HopEnd { T = target, Arrive = arrive.Norm(), Straight = straight, Clear = ArriveClear(w, C, target, m) });
            if (m != null && m.W == 1 && m.H == 1 && !m.HasHome && !m.Foot && !m.SidePorts && !CordEntry.AtCorners(m.DefName))
                foreach (Cell side in new[] { new Cell(m.X0, m.Z0 + 1), new Cell(m.X0 + 1, m.Z0), new Cell(m.X0, m.Z0 - 1), new Cell(m.X0 - 1, m.Z0) })
                {
                    V2 t2 = m.Kind == MachineKind.Lamp ? LampEntry(m, side.Centre) : CordGraph.PlugPoint(m, side, g.Slides(m));
                    if (V2.Dist(t2, target) < 0.05 || !w.IsWalkable(t2.Floor)) continue;
                    V2 a2 = IntoMachine(m, t2);
                    if (g.Slides(m) || CordGraph.BaseLampApproach(m)) a2 = CordGraph.SlideArrive(m, t2, a2);
                    double s2 = CordGraph.BaseLampApproach(m)
                        ? Math.Max(straight, 0.3) : straight;
                    o.Add(new HopEnd { T = t2, Arrive = a2.Norm(), Straight = s2, Clear = ArriveClear(w, C, t2, m) });
                }
            return o;
        }

        /// <summary>
        /// A short cord laid again whole, from one fitting's straight bit to the other's: the Dubins path between the two poses at <see cref="HopRadii"/> (no tighter than a heap
        /// cable's turn), bowed off to a side in one lazy C or S for its slack, flat where it leaves and meets each straight bit. The laid cord's ends were each come round to on their
        /// own, so a junction box a cell or two from its machine sent a "&lt;" or a hook into one of them (live, every look, pass 18). Of the draws the bar counts clean, on clear ground and
        /// with no straight rod, the one whose length lies nearest a loose cord's (a drawn multiple of the gap round <see cref="HopSlack"/>) is kept; null when none is clean.
        /// </summary>
        private static List<V2> HopWhole(CordWorld w, CordGraph g, CordEdge e, List<V2> C, BuildOptions opt, LaidPiece piece, string key, Func<Cell, bool> isLive)
        {
            List<HopEnd> endsA = HopEnds(w, g, e, true, C, opt), endsB = HopEnds(w, g, e, false, C, opt);
            if (endsA.Count == 0 || endsB.Count == 0) { HopWhy?.Invoke(piece.EndA + "|" + piece.EndB + " no ends " + endsA.Count + "/" + endsB.Count); return null; }
            var why = HopWhy == null ? null : new Dictionary<string, int>();
            void No(string t) { if (why != null) why[t] = why.TryGetValue(t, out int k) ? k + 1 : 1; }
            CordNode na = g.Nodes[e.A], nb = g.Nodes[e.B];
            bool lampA = CordGraph.BaseLampApproach(na.IsMachine ? na.Machine : null);
            bool lampB = CordGraph.BaseLampApproach(nb.IsMachine ? nb.Machine : null);
            CordRng r = CordRng.Of(opt.Seed, "hop", key);
            List<V2> boxes = OtherBoxes(g, e);
            int sg = r.Sign();
            double aim = r.Range(HopSlack - 0.1, HopSlack + 0.12), sBias = r.Range(-0.08, 0.08);
            List<V2> best = null;
            double bestCost = double.MaxValue;
            foreach (HopEnd A in endsA)
                foreach (HopEnd B in endsB)
                {
                    if (best == null) best = FitCorner(w, g, e, A, B, boxes, piece, na, nb);   // two fittings too close to come round between: one clean small turn, not a hook
                    if (best != null) { bestCost = 0; break; }
                }
            if (best != null) { HopWhy?.Invoke(piece.EndA + "|" + piece.EndB + " CORNER"); return best; }
            // a second pass, only when no path of half a turn or less is clean: the cord comes round (a box a cell from its machine with its arm facing
            // the machine's hookup: every way into a plug turns past half a turn; blind cycle 1, 23 hooks in 400 random scenes). The bar's own broad loop.
            for (int pass = 0; pass < 2 && best == null; pass++)
            foreach (HopEnd A in endsA)
                foreach (HopEnd B in endsB)
                {
                    V2 ea = A.T - A.Arrive * A.Straight, eb = B.T - B.Arrive * B.Straight;
                    double gap = Math.Max(V2.Dist(A.T, B.T), 0.3);
                    double ha = Math.Atan2(-A.Arrive.Z, -A.Arrive.X), hb = Math.Atan2(B.Arrive.Z, B.Arrive.X);
                    HopEnd a0 = A, b0 = B;
                    Func<V2, bool> clear = q => (!lampA || a0.Clear(q)) && (!lampB || b0.Clear(q))
                        && (V2.Dist(q, a0.T) < 0.3 || V2.Dist(q, b0.T) < 0.3
                            || (a0.Clear(q) && b0.Clear(q) && !boxes.Any(bx => V2.Dist(q, bx) < BoxKeepOff)));
                    foreach (double rad in HopRadii)
                        foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(ea, ha, eb, hb, rad).OrderBy(d => d.Len).Take(pass == 0 ? 2 : 4))
                        {
                            if (pass == 1 && best != null) break;   // the coming-round pass takes its first clean draw: it runs only where nothing else would do
                            if (dp.Turning > (pass == 0 ? Math.PI : HopLoopTurn) || (pass == 1 && rad < HopLoopR)) { No("turns"); continue; }
                            var basePts = new List<V2> { ea };
                            basePts.AddRange(CordShape.Dubins.Sample(ea, ha, dp, 0.05));
                            if (basePts.Count < 3) { No("short"); continue; }
                            double[] cl = Geo.CumLen(basePts);
                            double Lb = cl[cl.Length - 1];
                            var nrm = new V2[basePts.Count];
                            for (int k = 0; k < basePts.Count; k++) { Geo.TanNorm(basePts, k, out _, out V2 nn); nrm[k] = nn; }
                            for (int shape = 0; shape < 2; shape++)
                                foreach (double f in HopDepths)
                                    foreach (int side in new[] { sg, -sg })
                                    {
                                        if (pass == 1 && best != null) break;
                                        if (f == 0 && (side != sg || shape == 1)) continue;
                                        double D = side * f * Lb;
                                        var mid = new List<V2>(basePts.Count);
                                        bool ok = true;
                                        for (int k = 0; k < basePts.Count && ok; k++)
                                        {
                                            double u = cl[k] / Lb, s1 = Math.Sin(Math.PI * u);
                                            double y = shape == 0 ? s1 * s1 : Math.Sin(2 * Math.PI * u) * s1 * 1.3;
                                            V2 q = basePts[k] + nrm[k] * (D * y);
                                            if (!clear(q)) ok = false;
                                            mid.Add(q);
                                        }
                                        if (!ok) { No("ground"); continue; }
                                        var P = new List<V2>();
                                        int na2 = Math.Max(1, (int)Math.Round(A.Straight / 0.05)), nb2 = Math.Max(1, (int)Math.Round(B.Straight / 0.05));
                                        for (int q = 0; q < na2; q++) P.Add(A.T - A.Arrive * (A.Straight * q / na2));
                                        P.AddRange(mid);
                                        for (int q = 1; q <= nb2; q++) P.Add(eb + B.Arrive * (B.Straight * q / nb2));
                                        P[P.Count - 1] = B.T;
                                        double ratio = Geo.Length(P) / gap;
                                        if (ratio > HopMaxRatio && (pass == 0 || Geo.Length(P) > gap + HopLoopTurn * rad)) { No("long"); continue; }
                                        bool rod = CordShapeAudit.LongestRod(P, out _) >= CordShapeAudit.RodLen;
                                        // a loose cord, not a taut one: short of the slack census's 1.15 it costs, a straight rod costs more
                                        double cost = Math.Abs(ratio - aim) + (ratio < 1.15 ? 0.4 : 0) + (rod ? 1 : 0) + (shape == 1 ? 0.04 + sBias : 0) + 0.01 * (rad - HopRadii[0]);
                                        // a draw no cheaper than the best so far is never taken, so its bends are not read (the bend read is most of a hop's cost; the same draw wins: gss_last lay cost)
                                        if (cost >= bestCost) { No("worse"); continue; }
                                        if (na.IsMachine && na.Machine != null) P = IntoArt(P, true, na.Machine, g.Slides(na.Machine));
                                        if (nb.IsMachine && nb.Machine != null) P = IntoArt(P, false, nb.Machine, g.Slides(nb.Machine));
                                        P = PastFace(P, true, na);
                                        P = PastFace(P, false, nb);
                                        if (CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, P) > 0) { No("bends"); continue; }
                                        best = P; bestCost = cost;
                                    }
                        }
                }
            if (why != null) HopWhy(piece.EndA + "|" + piece.EndB + (best != null ? " LAID " + bestCost.ToString("0.00") : " none") + " ends " + endsA.Count + "/" + endsB.Count + " " + string.Join(" ", why.Select(kv => kv.Key + ":" + kv.Value))
                                    + " A " + string.Join(";", endsA.Select(h => h.T + "<" + h.Arrive + "/" + h.Straight.ToString("0.00"))) + " B " + string.Join(";", endsB.Select(h => h.T + "<" + h.Arrive + "/" + h.Straight.ToString("0.00"))));
            return best;
        }

        /// <summary>
        /// A lead between two fittings that face across a corner too close to come round at the bar's radius (<see cref="CordShapeAudit.FittingsForce"/>: a box on a mast's pole and
        /// the wall plate beside it, a box and the box a diagonal cell off): the plain Dubins path between their straight bits at the widest of <see cref="FitRadii"/> that turns no
        /// further than the facings ask, so the cord makes one clean small turn. Laid by the grid it hooked past the corner and back (live, every look's mast foot), and
        /// <see cref="SmoothBends"/> threw a ring there (blind judge p18b). Null when the fittings do not force a bend or no clean turn lies on clear ground.
        /// </summary>
        private static List<V2> FitCorner(CordWorld w, CordGraph g, CordEdge e, HopEnd A, HopEnd B, List<V2> boxes, LaidPiece piece, CordNode na, CordNode nb)
        {
            if (na.IsMachine || nb.IsMachine) return null;
            V2 ea = A.T - A.Arrive * A.Straight, eb = B.T - B.Arrive * B.Straight;
            double ha = Math.Atan2(-A.Arrive.Z, -A.Arrive.X), hb = Math.Atan2(B.Arrive.Z, B.Arrive.X);
            var probe = new List<V2> { A.T, ea, eb, B.T };
            if (V2.Dist(ea, eb) > CordShapeAudit.FitForceLen) return null;
            foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(ea, ha, eb, hb, CordShapeAudit.FitForceR))
                if (dp.Turning <= CordShapeAudit.FitForceTurn) return null;
            double need = Math.Abs(Wrap(hb - ha));
            Func<V2, bool> clear = q => V2.Dist(q, A.T) < 0.3 || V2.Dist(q, B.T) < 0.3 || (A.Clear(q) && B.Clear(q) && !boxes.Any(bx => V2.Dist(q, bx) < BoxKeepOff));
            // last, the S straight from tip to tip: two boxes a cell apart facing the same way leave too little room for both straight bits and a round S
            // (blind cycle 1: an S-hook between two such arms, sharp 92 where the bar forces only 45)
            for (int tipToTip = 0; tipToTip < 2; tipToTip++)
            {
            if (tipToTip == 1) { ea = A.T; eb = B.T; A.Straight = 0; B.Straight = 0; }
            foreach (double rad in tipToTip == 0 ? FitRadii : FitTipRadii)
                foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(ea, ha, eb, hb, rad).OrderBy(d => d.Turning))
                {
                    if (dp.Turning > Math.Max(need + FitTurnSpare, Math.PI)) break;   // a corner or a lazy S, never a loop
                    List<V2> arc = CordShape.Dubins.Sample(ea, ha, dp, 0.05);
                    if (arc.Count == 0 || !arc.All(clear)) continue;
                    var P = new List<V2>();
                    int na2 = Math.Max(1, (int)Math.Round(A.Straight / 0.05)), nb2 = Math.Max(1, (int)Math.Round(B.Straight / 0.05));
                    for (int q = 0; q < na2; q++) P.Add(A.T - A.Arrive * (A.Straight * q / na2));
                    P.Add(ea);
                    P.AddRange(arc);
                    for (int q = 1; q <= nb2; q++) P.Add(eb + B.Arrive * (B.Straight * q / nb2));
                    P[P.Count - 1] = B.T;
                    P = PastFace(P, true, na);
                    P = PastFace(P, false, nb);
                    if (CordShapeAudit.Unforced(w, piece.EndA, piece.EndB, P) > 0) continue;
                    return P;
                }
            }
            return null;
        }

        /// <summary><see cref="FitCorner"/>'s radii, widest first (cells); tip to tip, down to the 0.26 a forced turn may take (0.2 cell turning 44 degrees).</summary>
        private static readonly double[] FitRadii = { 0.6, 0.52, 0.45, 0.38, 0.32 }, FitTipRadii = { 0.38, 0.32, 0.29, 0.26 };
        /// <summary>How much further than the two facings ask <see cref="FitCorner"/>'s turn may go, radians.</summary>
        private const double FitTurnSpare = 0.3;

        /// <summary>Ground a slackened lead's lobe keeps off: every other box, strip and plate this edge does not end at (<see cref="BoxKeepOff"/>, as <see cref="HopWhole"/>).</summary>
        /// <summary>Off every fitting the cord does not end at. (The live cut end's join keeps to this: what it may do at its own far fitting is
        /// CordLiveEnd.Site.OnFar's, never back over it once left; the slack's stricter rule, below, left a cut end a cell in front of
        /// its box with no join: 8 of 126,730 live ends in the whole census.)</summary>
        private static Func<V2, bool> OtherBoxClear(CordGraph g, CordEdge e)
        {
            List<V2> boxes = OtherBoxes(g, e);
            return q => { foreach (V2 bx in boxes) if (V2.Dist(q, bx) < BoxKeepOff) return false; return true; };
        }

        private static Func<V2, bool> SlackClear(CordGraph g, CordEdge e, BuildOptions opt)
        {
            List<V2> boxes = OtherBoxes(g, e);
            Func<V2, bool> own = OwnBoxClear(g, e, opt);
            return q =>
            {
                foreach (V2 bx in boxes) if (V2.Dist(q, bx) < BoxKeepOff) return false;
                return own(q);
            };
        }

        /// <summary>Whether a box lies under the machine its cord runs to (a standing lamp on the very conduit cell it is hooked to: measured
        /// live, RebuildPerDigChecks.LiveScene). The lead comes out from under that machine and goes back under it; the box end is not
        /// laid at an arm (FitEnds) and the cord may lie round the box (OwnBoxClear). Whether that lead should be drawn at all is the owner's
        /// question (questions.md, the run of 2026-11-17).</summary>
        private static bool UnderOwnMachine(CordNode box, CordNode far) => far.IsMachine && far.Machine != null && far.Machine.Contains(box.Cell);

        /// <summary>Whether a point keeps off the cord's own boxes, but for the arm it leaves each by: slack laid round a box came back across
        /// another of its arms' tips (random world 109: read there as a cord leaving that arm 73 degrees off).</summary>
        private static Func<V2, bool> OwnBoxClear(CordGraph g, CordEdge e, BuildOptions opt)
        {
            CordNode na = g.Nodes[e.A], nb = g.Nodes[e.B];
            // (a power strip takes its cords on its sockets, along its side: the box's rule is not its rule)
            bool ja = na.Type == NodeType.Junction && opt.PileFor(na.Cell) != PileArt.Strips, jb = nb.Type == NodeType.Junction && opt.PileFor(nb.Cell) != PileArt.Strips;
            if (!ja && !jb) return q => true;
            V2 aa = ja ? ArmDir(g, e, true) : default(V2), ab = jb ? ArmDir(g, e, false) : default(V2);
            bool OwnBox(V2 q, V2 pos, V2 arm)
            {
                V2 d = q - pos;
                if (d.Len >= BoxKeepOff) return false;
                return Dot(d, arm) < 0 || Math.Abs(d.X * arm.Z - d.Z * arm.X) > OwnArmHalf;
            }
            // (a box under the cord's own machine, a lamp standing on the conduit it is hooked to, is hidden by that machine: UnderOwnMachine)
            if (ja && UnderOwnMachine(na, nb)) ja = false;
            if (jb && UnderOwnMachine(nb, na)) jb = false;
            if (!ja && !jb) return q => true;
            return q => !(ja && OwnBox(q, na.Pos, aa)) && !(jb && OwnBox(q, nb.Pos, ab));
        }
        /// <summary>Half the width of the corridor along its own arm a cord may lie in near its own box: the arm's own thickness (0.16 to 0.25 cell).</summary>
        private const double OwnArmHalf = 0.125;

        /// <summary>Lab trace of <see cref="HopWhole"/>: what each cord laid again whole met.</summary>
        internal static Action<string> HopWhy;
        /// <summary>Diagnostics only (judge_the_judge/Diag.cs): each LayEdge stage's strand, with the stage's name and the piece's ends. Null in the game.</summary>
        internal static Action<string, string, string, List<V2>> StepTrace;
        /// <summary>Test hook: each draw <see cref="LayEdge"/> lays of an edge (the kept one and every one it drew again), before it chooses. Null in the game. May be called
        /// from the lay threads.</summary>
        internal static Action<LaidPiece> DrawTrace;

        /// <summary>A whole-laid short cord's Dubins radii (cells): a heap cable's turn and wider.</summary>
        private static readonly double[] HopRadii = { HeapTurnR, 0.85, 1.0 };
        /// <summary>How deep a whole-laid short cord's bow is, as a share of its path; 0 is the plain Dubins path.</summary>
        private static readonly double[] HopDepths = { 0.3, 0.22, 0.15, 0.08, 0 };
        /// <summary>The length a whole-laid short cord aims at, as a multiple of the gap; it never takes one longer than <see cref="HopMaxRatio"/>.</summary>
        private const double HopSlack = 1.3, HopMaxRatio = 2.4;

        /// <summary>A strip right beside its supply can take a short captive lead straight under that supply's art.
        /// Null for device branches, socket connections, or a line that misses the supply.</summary>
        internal static List<V2> StripNub(CordGraph g, CordEdge e, BuildOptions opt)
        {
            foreach (bool atA in new[] { true, false })
            {
                VId v = atA ? e.A : e.B;
                CordNode nd = g.Nodes[v], far = g.Nodes[atA ? e.B : e.A];
                if (nd.Type != NodeType.Junction || !far.IsMachine || far.Machine == null || far.Machine.Foot
                    || CordGraph.BaseLampApproach(far.Machine) || opt.PileFor(nd.Cell) != PileArt.Strips
                    || CordEntry.AtCorners(far.Machine.DefName)) continue;   // a corner-entry device: its lead comes in at a corner (NubSkipsCorners)
                V2 ad = ArmDir(g, e, atA);
                var arm = new Cell((int)ad.X, (int)ad.Z);
                if (!g.MachineArmsOf(v).Contains(arm)) continue;
                StripPose sp = PoseStrip(g, v, opt.Seed);
                if (StripSocketFor(g, v, e, atA, sp) != StripLeadSeat) continue;
                var line = new List<V2>();
                double reached = -1;
                for (double t = 0; t <= StripNubReach; t += 0.05)
                {
                    V2 q = sp.LeadTip + sp.Along * t;
                    line.Add(q);
                    if (reached < 0 && far.Machine.Contains(q.Floor)) reached = t;
                    if (reached >= 0 && t >= reached + StripNubUnder) break;
                }
                if (reached < 0) continue;
                // At a switch the strip is posed on the stub's axis. Keep that short join straight.
                if (SwitchBeside(g, e, v, nd, sp.LeadArm) == null)
                {
                    int sgn = CordRng.Of(opt.Seed, "nub", nd.Cell.X, nd.Cell.Z).Sign();
                    for (int i = 0; i < line.Count; i++)
                        line[i] = line[i] + sp.Side * (sgn * StripNubBelly * reached * Math.Sin(Math.PI * Math.Min(1, i * 0.05 / Math.Max(reached, 0.05))));
                }
                if (atA) return line;
                line.Reverse();
                return line;
            }
            return null;
        }

        private const double StripNubReach = 1.8, StripNubUnder = 0.3, StripNubBelly = 0.12;

        /// <summary>A junction box right beside a machine, its arm pointing at it: the lead is the arm's own short plug on straight under the machine's art. Laid to the machine's plug
        /// point, which sits at or behind the arm's tip, it swung out sideways and hooked back in a 140-degree V beside the box (live, every look: a lamp over its box, a battery on
        /// its run). Null when this edge is no such lead, the box is a blob or a strip, or the arm's line misses the machine within <see cref="BoxNubReach"/>.</summary>
        private static List<V2> BoxNub(CordWorld w, CordGraph g, CordEdge e, BuildOptions opt)
        {
            foreach (bool atA in new[] { true, false })
            {
                VId v = atA ? e.A : e.B;
                CordNode nd = g.Nodes[v], far = g.Nodes[atA ? e.B : e.A];
                // NubSkipsCorners (GSS 0.3.0 walk, station 47, 2026-12-01): the arm's straight plug lands on the middle of the
                // device's side, the pipe port of a device that declares CordEntryMode.Corners; its lead takes the routed lay to the corner
                if (nd.Type != NodeType.Junction || nd.IsBlob || !v.IsCellish || !far.IsMachine || far.Machine == null
                    || far.Machine.Foot || opt.PileFor(nd.Cell) == PileArt.Strips
                    || CordEntry.AtCorners(far.Machine.DefName)) continue;
                V2 a = ArmDir(g, e, atA);
                if (!g.MachineArmsOf(v).Contains(new Cell((int)a.X, (int)a.Z))) continue;
                MachineInfo m = far.Machine;
                if (m.Contains(nd.Cell)) continue;
                if (CordGraph.BaseLampApproach(m))
                {
                    // A standing lamp directly south of a junction box: drop straight behind the post into the foot
                    // instead of kicking out sideways from behind the bulb into a D-loop.
                    if (a.Z < -0.5 && nd.Cell.X == m.X0 && nd.Cell.Z == m.Z0 + 1)
                    {
                        V2 start = nd.Pos + a * (ArmTuck * JunctionScale);
                        V2 target = ArtTarget(m);
                        var direct = new List<V2>();
                        int steps = Math.Max(2, (int)Math.Ceiling(V2.Dist(start, target) / 0.05));
                        for (int k = 0; k <= steps; k++)
                            direct.Add(start + (target - start) * (k / (double)steps));
                        if (atA) return direct;
                        direct.Reverse();
                        return direct;
                    }
                    continue;
                }
                double under = StripNubUnder + ArtInset(m, a);
                V2 tip = nd.Pos + a * (ArmTuck * JunctionScale);
                double reached = -1;
                for (double t = 0; t <= BoxNubReach; t += 0.05)
                    if (m.Contains((tip + a * t).Floor)) { reached = t; break; }
                if (reached < 0) continue;
                // a cord, not a rod: one smooth bow to a side, flat where it leaves the arm and where it goes in under the art (sin squared), deeper the longer the gap.
                // Under BowTurn a cell its heading never turns past the bar's 90 degrees (its widest swing is 2 atan(pi depth / gap))
                CordRng r = CordRng.Of(opt.Seed, "nub", nd.Cell.X, nd.Cell.Z);
                int sgn = r.Sign();
                double gap = reached + 0.05, depth = Math.Min(gap * Math.Tan(BowTurn / 2) / Math.PI, StripNubBelly * reached + (reached > 0.4 ? r.Range(0.1, 0.22) * gap : 0));
                V2 side = new V2(-a.Z, a.X);
                var line = new List<V2>();
                bool clear = true;
                for (double t = 0; t <= reached + 1e-6; t += 0.05)
                {
                    double u = Math.Min(1, t / gap), b = Math.Sin(Math.PI * u);
                    V2 q = tip + a * t + side * (sgn * depth * b * b);
                    if (t < reached && !NubGround(w, m, q)) { clear = false; break; }
                    line.Add(q);
                }
                if (!clear) continue;
                if (line.Count < 2) line.Add(tip + a * 0.05);
                // on under the art to the centroid, as every machine end goes
                line = IntoArt(line, false, m, g.Slides(m));
                if (atA) return line;
                line.Reverse();
                return line;
            }
            return null;
        }

        /// <summary>How far past its arm's tip a junction box's machine may begin for the arm to plug straight into it, cells: the box beside it, or one cell between.</summary>
        private const double BoxNubReach = 1.6;
        /// <summary>The most a box's bowed lead swings its heading, radians (well under the bar's 90 degrees).</summary>
        private const double BowTurn = 70 * Math.PI / 180;

        /// <summary>Ground a box's lead may cross before its machine: walkable, no furniture, no other machine.</summary>
        private static bool NubGround(CordWorld w, MachineInfo own, V2 q)
        {
            Cell c = q.Floor;
            if (!w.IsWalkable(c) || w.IsFurniture(c) || w.IsDoor(c)) return false;
            foreach (MachineInfo o in w.Machines)
                if (o.Contains(c) && !(o.X0 == own.X0 && o.Z0 == own.Z0 && o.W == own.W && o.H == own.H)) return false;
            return true;
        }

        /// <summary>How far a diving cord runs on past the face into a wall, rock or building (hidden by it), cells. Water: 0,
        /// the cord meets the water's edge like a conduit stub into water.</summary>
        internal static double DiveOverrun(BlockKind k) => k == BlockKind.Water ? 0 : k == BlockKind.Cover ? UnderCoverDepth : PastFaceDepth;

        /// <summary>The plate drawn where a cord dives into / comes out of a barrier: a wall plate on a wall, a hole in rock,
        /// nothing for water or a building, powered (Device) or not (Cover): the building's own art hides the cord; water has no plate art.</summary>
        internal static DecalKind? DivePlate(BlockKind k) => k == BlockKind.Wall ? DecalKind.StubWall : k == BlockKind.Rock ? DecalKind.StubRock : (DecalKind?)null;

        /// <summary>Dive-through lay (owner 2026-10-06): the plan's surface sections are laid as separate strands, each ending
        /// square on its dive face (straight in along the face normal, on just past the face) with a plate on each wall/rock
        /// face; the edge's own end art goes only on the first section's start and the last section's end.</summary>
        private static LaidPiece LayDiving(CordWorld w, CordGraph g, CordEdge e, string key, BuildOptions opt, Func<Cell, bool> isLive,
                                           LaidPiece piece, CordPlan pl, CordNode na, CordNode nb)
        {
            LayParams prm = opt.Lay;
            if ((na.Type == NodeType.Terminal && !na.Seam) || (nb.Type == NodeType.Terminal && !nb.Seam)) prm = prm.WithoutShortBow();
            CordRng rr = CordRng.Of(opt.Seed, "cord", key, "dive");
            int nsec = pl.Dives.Count + 1;
            var secC = new List<List<V2>>();
            for (int si = 0; si < nsec; si++)
            {
                int a = si == 0 ? 0 : pl.Dives[si - 1].Index + 1, b = si == nsec - 1 ? pl.Points.Count - 1 : pl.Dives[si].Index;
                List<V2> C = CordPlanner.RoundCorners(pl.Points.GetRange(a, b - a + 1));
                CordLayer.ProjectOut(w, C);
                secC.Add(C);
            }
            int n = rr.Int(prm.CordsMin, Math.Max(prm.CordsMin, prm.CordsMax));
            if (DeviceLead(na, nb)
                || ((na.Type == NodeType.Junction || na.Type == NodeType.Tangle) && opt.PileFor(na.Cell) == PileArt.Strips)
                || ((nb.Type == NodeType.Junction || nb.Type == NodeType.Tangle) && opt.PileFor(nb.Cell) == PileArt.Strips)) n = 1;
            double slack = rr.Range(prm.SlackLo, prm.SlackHi) * prm.SlackScale;
            int limpSideA = CordRng.Of(opt.Seed, "limp", na.Cell.X, na.Cell.Z).Sign();
            int limpSideB = CordRng.Of(opt.Seed, "limp", nb.Cell.X, nb.Cell.Z).Sign();
            double laid = 0, Ltot = 0;
            foreach (List<V2> C in secC) Ltot += Geo.Length(C);
            for (int i = 0; i < n; i++)
            {
                double lat = n == 1 ? 0 : (i - (n - 1) / 2.0) * 0.1;
                for (int si = 0; si < nsec; si++)
                {
                    List<V2> C = secC[si];
                    double L = Geo.Length(C);
                    double[] cl = Geo.CumLen(C);
                    var P = new List<V2>(C.Count);
                    for (int k = 0; k < C.Count; k++)
                    {
                        Geo.TanNorm(C, k, out V2 t, out V2 nn);
                        double ramp = Math.Min(1, Math.Min(cl[k], L - cl[k]) / 0.3) * 0.6 + 0.4;
                        P.Add(C[k] + nn * (lat * ramp));
                    }
                    double maxExtra = prm.SlackScale <= 0 ? 0 : Math.Min(Math.Max(slack * L, prm.MinExtra * Math.Min(1, prm.SlackScale)), prm.MaxExtra);
                    SettleStats settle = null;
                    if (L > 1.2 && prm.SlackScale > 0)
                        P = SprawlOnce(w, P, C, prm, slack, maxExtra, opt.Seed, key, i, n, si, out settle);
                    bool diveA = si > 0, diveB = si < nsec - 1;
                    if (!diveA) P = AttachEnd(w, g, e, true, P, i, n, opt);
                    if (!diveB) P = AttachEnd(w, g, e, false, P, i, n, opt);
                    // each dive end arrives square on its face, straight in along the face normal
                    if (diveA) { DiveSpan d = pl.Dives[si - 1]; P = CordLayer.Approach(w, P, false, d.OutFace, d.OutInto, 0.15); }
                    if (diveB) { DiveSpan d = pl.Dives[si]; P = CordLayer.Approach(w, P, true, d.InFace, d.InInto, 0.15); }
                    if (!diveA && na.Type == NodeType.Terminal && !na.Seam && !isLive(na.Cell)) CordLayer.LimpTail(w, P, false, limpSideA, i);
                    if (!diveB && nb.Type == NodeType.Terminal && !nb.Seam && !isLive(nb.Cell)) CordLayer.LimpTail(w, P, true, limpSideB, i);
                    bool fell = false;
                    if (P.Skip(1).Take(Math.Max(0, P.Count - 2)).Any(q => !w.IsWalkable(q.Floor)))
                    {
                        P = new List<V2>(C);
                        if (!diveA) P = AttachEnd(w, g, e, true, P, i, n, opt);
                        if (!diveB) P = AttachEnd(w, g, e, false, P, i, n, opt);
                        if (diveA) { DiveSpan d = pl.Dives[si - 1]; P = CordLayer.Approach(w, P, false, d.OutFace, d.OutInto, 0.15); }
                        if (diveB) { DiveSpan d = pl.Dives[si]; P = CordLayer.Approach(w, P, true, d.InFace, d.InInto, 0.15); }
                        fell = true;
                    }
                    if (!fell && prm.FairBends) P = CordShape.Fair(w, P, diveA ? 0.2 : FairPin(na, isLive), diveB ? 0.2 : FairPin(nb, isLive), CordShapeAudit.OwnMachines(w, piece.EndA, piece.EndB));
                    if (!diveA && na.IsMachine && na.Machine != null) P = IntoArt(P, true, na.Machine, g.Slides(na.Machine));
                    if (!diveB && nb.IsMachine && nb.Machine != null) P = IntoArt(P, false, nb.Machine, g.Slides(nb.Machine));
                    if (!diveA) P = PastFace(P, true, na);
                    if (!diveB) P = PastFace(P, false, nb);
                    if (!diveA) P = WallPlugTail(P, true, na, opt);
                    if (!diveB) P = WallPlugTail(P, false, nb, opt);
                    if (diveA)
                    {
                        DiveSpan d = pl.Dives[si - 1];
                        P = Overrun(P, true, d.OutFace, d.OutInto, DiveOverrun(d.OutKind));
                        if (d.OutKind == BlockKind.Wall)
                            P = WallPlugTail(P, true, new CordNode
                            {
                                Type = NodeType.StubWall, Cell = piece.Owner, Face = d.OutFace, Into = d.OutInto
                            }, opt);
                    }
                    if (diveB)
                    {
                        DiveSpan d = pl.Dives[si];
                        P = Overrun(P, false, d.InFace, d.InInto, DiveOverrun(d.InKind));
                        if (d.InKind == BlockKind.Wall)
                            P = WallPlugTail(P, false, new CordNode
                            {
                                Type = NodeType.StubWall, Cell = piece.Owner, Face = d.InFace, Into = d.InInto
                            }, opt);
                    }
                    if (!fell) P = CordShape.Unfold(w, P, LimpSkip(na, nb, isLive));
                    // a device standing at the plate: no floor between the wall and its footprint, so the cord goes straight in under it (no plug of its own, EndDecor)
                    if (diveA != diveB && DeviceAtFace(diveA ? nb : na, diveA ? pl.Dives[si - 1].OutFace : pl.Dives[si].InFace, diveA ? pl.Dives[si - 1].OutInto : pl.Dives[si].InInto))
                        P = StraightIn(P, diveA, diveA ? nb.Machine : na.Machine, diveA ? pl.Dives[si - 1].OutInto : pl.Dives[si].InInto);
                    List<CordTie> ties = null;
                    if (!fell && prm.FairBends)
                    {
                        P = PlugExits(w, g, e, piece, P, opt, !diveA, !diveB, out ties);
                        if (!diveA) P = RoundLampArrival(w, g, e, P, ties, true);
                        if (!diveB) P = RoundLampArrival(w, g, e, P, ties, false);
                    }
                    if (prm.FairBends || FinalKinkLog)
                        P = FinalCurvature(w, g, e, P, ties, key, i, !diveA, !diveB, si, prm.FairBends);
                    piece.Strands.Add(new CordStrand { Pts = P, S0 = rr.Value(), FellBack = fell, Settle = settle, DiveA = diveA, DiveB = diveB, DoorStrays = CordShape.DoorStrays(w, P, C), Ties = ties, Lay = "dive" });
                    laid += Geo.Length(P);
                }
            }
            foreach (DiveSpan d in pl.Dives)
            {
                DiveDecor(piece, d.InFace, d.InInto, d.InKind, false, opt);
                DiveDecor(piece, d.OutFace, d.OutInto, d.OutKind, true, opt);
            }
            piece.Dives = pl.Dives.Count;
            piece.PathLen = Ltot;
            piece.LaidRatio = n > 0 ? laid / n / Math.Max(Ltot, 1e-6) : 0;
            EndDecor(w, g, e, e.A, na, piece, true, opt, isLive);
            EndDecor(w, g, e, e.B, nb, piece, false, opt, isLive);
            SeatPlugTails(g, e, piece, opt);
            LiveEnds(w, piece, na, nb, isLive, opt, OtherBoxClear(g, e), StubPicker(w, g, e, piece, na, nb, opt));
            StepTrace?.Invoke("live", piece.EndA, piece.EndB, piece.Strands.Count > 0 ? piece.Strands[0].Pts : null);
            FitEnds(w, g, e, piece, na, nb, isLive, opt, SlackClear(g, e, opt));
            StepTrace?.Invoke("fit", piece.EndA, piece.EndB, piece.Strands.Count > 0 ? piece.Strands[0].Pts : null);
            UnkinkPiece(w, g, e, piece, na, nb, opt, isLive);
            AlignFrayDecals(piece, na, nb, isLive);
            StepTrace?.Invoke("unkink", piece.EndA, piece.EndB, piece.Strands.Count > 0 ? piece.Strands[0].Pts : null);
            // a dived cord's route depends on walls anywhere (a door opened far off may give it a surface route): its corridor
            // is the whole map, so any walkability change re-plans it
            piece.CX0 = 0; piece.CZ0 = 0; piece.CX1 = w.Width - 1; piece.CZ1 = w.Height - 1;
            return piece;
        }

        /// <summary>Whether a machine's own footprint begins at a dive's face: the cord comes out of the wall under it.</summary>
        private static bool DeviceAtFace(CordNode nd, V2 face, V2 into) =>
            nd.IsMachine && nd.Machine != null && !nd.Machine.SidePorts && !nd.Machine.HasHome && nd.Machine.Contains((face - into * 0.1).Floor);

        /// <summary>The cord of a device standing at the plate (<see cref="DeviceAtFace"/>): from the wall straight out under the machine, to its middle's depth (past the
        /// wall plug's boot and the slope rule's chord at least).</summary>
        private static List<V2> StraightIn(List<V2> P, bool wallAtStart, MachineInfo m, V2 into)
        {
            V2 tip = wallAtStart ? P[0] : P[P.Count - 1], mid = new V2(m.X0 + m.W / 2.0, m.Z0 + m.H / 2.0);
            double len = Math.Max(Dot(mid - tip, into * -1), (CordAudit.PlugFaceU + ExtPlugBootU) * WallPlugScale + PastFaceDepth + SeatNeck + 0.05);
            int k = Math.Max(2, (int)Math.Ceiling(len / CordLiveEnd.Step));
            var o = new List<V2>(k + 1);
            for (int i = 0; i <= k; i++) o.Add(tip - into * (len * i / k));
            if (!wallAtStart) o.Reverse();
            return o;
        }

        /// <summary>An east/west outlet that got a plug prints from the plugged art (owner 2026-11-09 "Yes all": its receptacle
        /// tabs peeked 1-2 px out beside the plug's head). The south face's art carries its own plug; north stays as it was.</summary>
        private static void MarkPlugged(LaidPiece piece, int outlet, V2 into)
        {
            if (WallMount.FaceOf(into) != WallFaceKind.Side || piece.Decals.Count <= outlet + 1) return;
            CordDecal d = piece.Decals[outlet];
            d.Plugged = true;
            piece.Decals[outlet] = d;
        }

        /// <summary>Dive faces use the same fittings as conduit stubs: a Modern wall crossing has a receptacle and seated
        /// plug on each face, with no strand drawn through the wall between them.</summary>
        private static void DiveDecor(LaidPiece piece, V2 face, V2 into, BlockKind kind, bool atStart, BuildOptions opt)
        {
            if (kind == BlockKind.Wall && opt.PileFor(piece.Owner) == PileArt.Strips)
            {
                int outlet = piece.Decals.Count;
                piece.Decals.Add(WallMount.OutletDecal(face, into));
                if (WallMount.FaceOf(into) == WallFaceKind.South) return;
                foreach (CordStrand s in piece.Strands)
                {
                    if (!(atStart ? s.DiveA : s.DiveB)) continue;
                    V2 t = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1];
                    if (V2.Dist(t, face + into * PastFaceDepth) > 0.2) continue;
                    V2 sd = Side(into);
                    V2 headFace = face + into * WallPlugSeat(into) + sd * ((t - face).X * sd.X + (t - face).Z * sd.Z);
                    piece.Decals.Add(WallPlug(headFace, into));
                }
                MarkPlugged(piece, outlet, into);
                return;
            }
            DecalKind? plate = DivePlate(kind);
            if (plate.HasValue) piece.Decals.Add(WallMount.EntryDecal(plate.Value, face, into));
        }

        /// <summary>Run one end of P on from the face along into, to just past the face (the barrier hides the overrun).</summary>
        private static List<V2> Overrun(List<V2> P, bool atStart, V2 face, V2 into, double depth)
        {
            if (P.Count < 2) return P;
            V2 tip = atStart ? P[0] : P[P.Count - 1];
            V2 to = face + into * depth;
            double along = (to.X - tip.X) * into.X + (to.Z - tip.Z) * into.Z;
            if (along <= 0.005) return P;
            var o = new List<V2>(P);
            int k = Math.Max(1, (int)Math.Ceiling(along / 0.04));
            var ext = new List<V2>();
            for (int i = 1; i <= k; i++) ext.Add(tip + into * (along * i / k));
            if (atStart) { ext.Reverse(); o.InsertRange(0, ext); } else o.AddRange(ext);
            return o;
        }

        // ---------------------------------------------------------------- art fit (polish pass 2026-10-02)
        // Geometry of the shipped art, measured from the PNGs in canvas units (1 = the decal's side):
        // Junction_Tape is a T whose arms (art +X, -X, -Z) meet 0.152 above the canvas centre;
        // Junction_Tin is a centred 4-arm cross. Wall plates and rock holes: WallMount (round 4).
        // Round 5 (owner 2026-10-04, station 4: "T and + power junctions look very poor quality: need to make the wires thinner,
        // and ensure the junction box connectors are thicker to cover them. Make + and T connectors be relatively the same
        // central size/center"): the boxes are drawn 1.15x (round-5 brick art, af013af66: arms 18-28 px of 128 -> 0.16-0.25
        // cells thick over a 0.08 wire), T and + at the SAME scale with their arm-meeting point on the node; the art draws
        // both as one brick, same size and centre (T = the X shifted up TapeAnchorZ).
        public const double JunctionScale = 1.15, TapeAnchorZ = 0.152, ArmTuck = 0.40;
        public const double PlugScale = 0.55, PlugInset = 0.05;

        public struct JunctionPose
        {
            public DecalKind Kind;
            public double Angle;
            internal V2 Centre;
            public int Arms;
            /// <summary>The + box's arms in use (CordDecal.Ports: E 1, N 2, W 4, S 8); 0 draws them all.</summary>
            public int Ports;
        }

        internal static V2 Snap4(V2 d)
        {
            if (Math.Abs(d.X) >= Math.Abs(d.Z)) return new V2(d.X < 0 ? -1 : 1, 0);
            return new V2(0, d.Z < 0 ? -1 : 1);
        }

        /// <summary>The cardinal direction an edge leaves a cell node in: toward the next cell of its chain. A blob junction
        /// reads it from the blob's middle, not from one of its cells.</summary>
        internal static V2 ArmDir(CordGraph g, CordEdge e, bool atA)
        {
            VId v = atA ? e.A : e.B;
            VId nxt = e.Via.Count > 0 ? (atA ? e.Via[0] : e.Via[e.Via.Count - 1]) : (atA ? e.B : e.A);
            Cell c = g.Nodes[v].Cell;
            V2 d;
            if (g.Nodes[v].IsBlob)
            {
                V2 toward = nxt.IsCellish ? nxt.A.Centre : (atA ? e.PB : e.PA);
                return Snap4(toward - g.Nodes[v].Pos);
            }
            if (nxt.IsCellish) d = new V2(nxt.A.X - c.X, nxt.A.Z - c.Z);
            else if (nxt.T == 's') d = nxt.A == c ? new V2(nxt.B.X - c.X, nxt.B.Z - c.Z) : new V2(nxt.A.X - c.X, nxt.A.Z - c.Z);
            else d = (atA ? e.PB : e.PA) - g.Nodes[v].Pos;
            return Snap4(d);
        }

        /// <summary>Which junction piece and how it is turned so an arm lies along every arriving cord:
        /// four directions take the tin cross, fewer the taped T with its missing arm where no cord comes.</summary>
        public static JunctionPose PoseJunction(CordGraph g, VId v, ulong seed)
        {
            CordNode nd = g.Nodes[v];
            CordRng r = CordRng.Of(seed, "jdecal", nd.Cell.X, nd.Cell.Z);
            HashSet<Cell> dirs = g.ArmsOf(v);
            // a box draws the arms its cords leave by, no other (the bar: no stub drawn bare while a cord is attached elsewhere on its piece).
            // Four ways the tin cross, three the taped T; fewer (two conduits side by side meeting at a box, a box in a crowd whose
            // cords share a side) the tin cross cut to the arms in use (art Junction_X_p<mask>, make_switch_masks.py). A blob's box sat
            // with all four arms whatever left it, and a two-way box wore the T with one arm bare.
            // (a spur's spare loop has its own arm)
            List<KeyValuePair<VId, KeyValuePair<V2, List<V2>>>> hanks = g.SpurHanks();
            if (hanks.Count > 0)
            {
                bool copied = false;
                foreach (var sh in hanks)
                {
                    if (!sh.Key.Equals(v)) continue;
                    if (!copied) { dirs = new HashSet<Cell>(dirs); copied = true; }
                    dirs.Add(new Cell((int)Math.Round(sh.Value.Key.X), (int)Math.Round(sh.Value.Key.Z)));
                }
            }
            int ports = 0;
            foreach (Cell c in dirs) ports |= c.X > 0 ? 1 : c.Z > 0 ? 2 : c.X < 0 ? 4 : 8;
            bool whole = dirs.Count >= 4 || dirs.Count == 0;
            if (nd.IsBlob || !v.IsCellish)
                return new JunctionPose { Kind = DecalKind.JunctionTin, Angle = 0, Centre = nd.Pos, Arms = whole ? 4 : dirs.Count, Ports = whole ? 0 : ports };
            if (dirs.Count >= 4)
                return new JunctionPose { Kind = DecalKind.JunctionTin, Angle = r.Int(0, 3) * Math.PI / 2, Centre = nd.Pos, Arms = 4 };
            if (dirs.Count != 3)
                return new JunctionPose { Kind = DecalKind.JunctionTin, Angle = 0, Centre = nd.Pos, Arms = whole ? 4 : dirs.Count, Ports = whole ? 0 : ports };
            var order = new[] { new Cell(0, 1), new Cell(1, 0), new Cell(0, -1), new Cell(-1, 0) };
            List<Cell> missing = order.Where(c => !dirs.Contains(c)).ToList();
            Cell m = missing[r.Int(0, missing.Count - 1)];
            double angle = Math.Atan2(m.Z, m.X) - Math.PI / 2;           // the art's missing arm is its +Z
            V2 anchor = new V2(0, TapeAnchorZ * JunctionScale);
            V2 rot = new V2(anchor.X * Math.Cos(angle) - anchor.Z * Math.Sin(angle), anchor.X * Math.Sin(angle) + anchor.Z * Math.Cos(angle));
            return new JunctionPose { Kind = DecalKind.JunctionTape, Angle = angle, Centre = nd.Pos - rot, Arms = 3 };
        }

        // ---------------------------------------------------------------- the Modern junction strip (d_modern_junction_strip)
        // PowerStrip.png (256x128, the art helper's redraw 2026-11-08), read off the PNG in canvas widths from its centre: four
        // sockets on art +Z, their dark-pixel centres at these X and StripHeadZ (a plug's head sits centred on its socket); no cord
        // is drawn on the strip, the strip's own lead ends under its +X end cap at (StripLeadX, StripLeadZ).
        public const double JunctionStripScale = 0.9, StripHeadZ = -0.049, StripLeadX = 0.39, StripLeadZ = -0.05;
        public static readonly double[] StripHeads = { -0.328, -0.128, 0.065, 0.264 };
        /// <summary>The plug head's centre (the tan box in Styles/ExtCord/Plug.png, x 94..122 of 128), in plug widths from the
        /// texture centre: a plug's centre stands this far out from its socket.</summary>
        public const double PlugHeadCentre = 0.344;
        /// <summary>Round 3 (owner 2026-11-08 5:18 PM: "Power strips don't plug into the sides, they plug in from above"): PlugTop.png, a plug seen
        /// from above seated face-on on its socket, body centred on the canvas, its strain-relief boot along art +X ending at PlugTopReach
        /// (cells, at PlugTopScale) as wide as the cord; the cord is drawn by code from that boot end (gss_sitting tools/r3_art.py measured both).</summary>
        public const double PlugTopScale = 0.3425, PlugTopReach = 0.1445;
        /// <summary>The side-view plug (Plug.png, tail stripped) where a Modern cord plugs into a side or the hidden north face of a wall: its
        /// head face (art +0.46) on the wall face; at this scale its boot end is the cord's width.</summary>
        public const double WallPlugScale = 0.72;
        /// <summary>Owner 2026-11-09 8:05 AM PST: "the plug doesn't cover the outlet graphic. Please make it shift in space to completely cover
        /// the image of the three prongs ... a displacement setting for east west plugs." How deep into the wall (cells, along into) the
        /// side-view plug's head face sits: on an east/west face the far edge of the outlet strip (WallMount.OutletDecal), so the head
        /// covers the whole receptacle and draws over it (OverFace); on the hidden north face it stays on the face line as before.</summary>
        internal static double WallPlugSeat(V2 into) =>
            WallMount.FaceOf(into) == WallFaceKind.Side ? WallMount.FaceMargin + WallMount.PlateDepth(WallFaceKind.Side) : 0.005;

        private static CordDecal WallPlug(V2 headFace, V2 into) =>
            new CordDecal(DecalKind.Plug, headFace - into * (CordAudit.PlugFaceU * WallPlugScale), Math.Atan2(into.Z, into.X), WallPlugScale)
            { OverFace = WallMount.FaceOf(into) == WallFaceKind.Side };

        /// <summary>Owner 2026-11-09 8:10 AM PST: "the wires don't leave the outlet plug at the right angle. You're not matching both position and slope.
        /// ... Match position AND slope, and match the slope where your adapter plug ENDS... that's the point that must agree." Where the side-view
        /// plug's strain-relief boot ends (ExtCord Plug.png's opaque tail end, art u = -ExtPlugBootU in plug widths from the texture centre), and how
        /// far along the cord past that point (cells) the cord eases from the plug's own axis back onto its laid course.</summary>
        public const double ExtPlugBootU = 0.102, SeatBlend = 0.4, SeatStiff = 1.6;
        /// <summary>How short (cells) the laid course left past a seated plug's ease may be before the ease runs on to the far end.</summary>
        private const double SeatTail = 0.2;
        /// <summary>How far past the boot a seated cord stays on the plug's axis before its ease turns it: past the slope rule's chord.</summary>
        private const double SeatNeck = 0.1;
        private static readonly Dictionary<(PileArt, double), string> pileBootTags = new Dictionary<(PileArt, double), string>();
        /// <summary>The cache key's per-end fitting tag: pile art plus the device plug's boot (a look changes where its plug ends).
        /// Interned per pair so an all-reused Build allocates nothing for it.</summary>
        private static string PileBootTag(PileArt pile, double boot)
        {
            lock (pileBootTags)
            {
                if (!pileBootTags.TryGetValue((pile, boot), out string tag))
                    pileBootTags[(pile, boot)] = tag = PileName(pile) + "/" + boot.ToString("0.###", System.Globalization.CultureInfo.InvariantCulture);
                return tag;
            }
        }

        /// <summary>Owner 2026-11-09 "Yes all" (plugs on devices other than power strips, seated the same way): where each look's device
        /// plug ends, measured from its Plug.png (opaque alpha, every one points along art +X, centred on the canvas row): Modern (ExtCord)
        /// 0.102, Industrial (StarWars) 0.047, Futuristic (Cybertek) 0.062, Scrapper (the root Jawa plug, taped tail) 0.203.</summary>
        public static double PlugBootU(string look)
        {
            switch (look)
            {
                case "Modern": return ExtPlugBootU;
                case "Industrial": return 0.047;
                case "Futuristic": return 0.062;
                default: return 0.203;
            }
        }
        private const double SeatStep = 0.04;

        /// <summary>A fitting a cord end leaves: the point where the fitting ends (Boot) and the way the cord leaves it (Out). A strip's own lead
        /// leaves from its tip under the strip's end cap (Lead: the boot is the strand's own tip).</summary>
        private sealed class PlugSeat { public V2 Boot, Out, LeadTip; public bool Lead; public int Decal = -1; }

        /// <summary>Owner 2026-11-09 "Yes all": a device plug whose cord's far end is this close (cells) to its boot (a junction box beside
        /// its machine) takes the whole lead as one ease from the plug's axis to that end, dropping the router's slack wiggle (a tight S).
        /// The plug itself never moves: the cord end stays on the machine's centroid.</summary>
        public const double DeviceSlideReach = 0.7;
        /// <summary>The longest cord (cells along it) that whole-lead ease may take: a short lead's slack S, never a laid loop (a lamp's cord
        /// coiling to a strip socket 0.6 cells away lost its loop and its seat to it: Conductor 2026-11-09, r3_11 allfix).</summary>
        public const double DeviceLeadArc = 2.0;

        private static double Dot(V2 a, V2 b) => a.X * b.X + a.Z * b.Z;

        /// <summary>Lays the end of every cord leaving a Modern side-view plug (an east/west wall plug, a device plug) or a power strip's own lead
        /// again so it agrees with the fitting in position AND slope where the fitting ends: straight along the plug's axis from the tip to the boot
        /// end, then a cubic eased from the axis onto the laid cord SeatBlend further on (owner 2026-11-09 8:10 AM). North wall plugs (no OverFace)
        /// and strip sockets (PlugTop, <see cref="CordPlugExit"/>) are left as they are.</summary>
        private static void SeatPlugTails(CordGraph g, CordEdge e, LaidPiece piece, BuildOptions opt)
        {
            if (piece.Strands.Count == 0) return;
            var seats = new List<PlugSeat>();
            // RIMMANDRAKE_BIND_SLACK_STUB_ANGLE_RULE_FOURTH_ASK (owner 2026-11-16, "hard wired into the mod"): every one-stub fitting a cord leaves,
            // read from the one per-art table the acceptance check reads (StubArt): plugs on every wall face, device and pile plugs, strip plugs
            var stubs = new List<StubArt.Stub>();
            int fit = 0;
            StubArt.OfPiece(piece, opt, stubs, ref fit);
            foreach (StubArt.Stub st in stubs)
            {
                if (st.Kind == "plug" || st.Kind == "wall plug")
                    seats.Add(new PlugSeat { Boot = st.T, Out = st.U, Decal = st.Kind == "plug" && piece.Decals[st.Decal].Scale == PlugScale ? st.Decal : -1 });
                else if (st.Kind == "strip plug")
                    seats.Add(new PlugSeat { LeadTip = st.T, Out = st.U, Lead = true });
            }
            foreach (bool atA in new[] { true, false })
            {
                VId v = atA ? e.A : e.B;
                CordNode nd = g.Nodes[v];
                if (nd.Type != NodeType.Junction || opt.PileFor(nd.Cell) != PileArt.Strips) continue;
                StripPose sp = PoseStrip(g, v, opt.Seed);
                if (StripSocketFor(g, v, e, atA, sp) != StripLeadSeat) continue;
                seats.Add(new PlugSeat { LeadTip = sp.LeadTip, Out = sp.Along, Lead = true });
            }
            if (seats.Count == 0) return;
            foreach (CordStrand s in piece.Strands)
            {
                if (s.Lifted || s.OverFace || s.Pts == null || s.Pts.Count < 2) continue;
                List<V2> P = s.Pts;
                int n = P.Count;
                // a dive end seats too: DiveDecor plugs a Modern wall crossing's strand ends into the wall
                PlugSeat a = s.WhipA > 0 ? null : SeatOf(seats, P[0]);
                PlugSeat b = s.WhipB > 0 ? null : SeatOf(seats, P[n - 1]);
                V2 bootA = a == null ? P[0] : SeatBoot(a, P[0]), bootB = b == null ? P[n - 1] : SeatBoot(b, P[n - 1]);
                if (a == null && b == null) continue;
                double[] cum = Geo.CumLen(P);
                double L = cum[n - 1];
                int jA = 0, jB = n - 1;
                if (a != null)
                {
                    double want = V2.Dist(P[0], bootA) + SeatBlend;
                    jA = -1;
                    for (int i = 1; i < n; i++)
                        if (cum[i] >= want && Dot(P[i] - bootA, a.Out) >= 0.05) { jA = i; break; }
                }
                if (b != null)
                {
                    double want = V2.Dist(P[n - 1], bootB) + SeatBlend;
                    jB = -1;
                    for (int i = n - 2; i >= 0; i--)
                        if (L - cum[i] >= want && Dot(P[i] - bootB, b.Out) >= 0.05) { jB = i; break; }
                }
                bool bridge = a != null && b != null && (jA < 0 || jB < 0 || jA >= jB);
                if (!bridge && a != null && jA < 0) jA = n - 1;
                if (!bridge && b != null && jB < 0) jB = 0;
                int jA0 = jA, jB0 = jB;
                // a course left shorter than SeatTail past the ease is the far fitting's own lead-in: ease right to that end, along its
                // own end direction, not from a tangent inside the router's wiggle (owner 2026-11-09 "Yes all": a box beside its machine)
                // a device plug close to its box: the whole lead is one ease, its slack wiggle dropped (a tight S between two fittings)
                if (!bridge && a != null && b == null && (L - cum[jA] < SeatTail || a.Decal >= 0 && V2.Dist(P[n - 1], bootA) < DeviceSlideReach && L < DeviceLeadArc)) jA = n - 1;
                if (!bridge && b != null && a == null && (cum[jB] < SeatTail || b.Decal >= 0 && V2.Dist(P[0], bootB) < DeviceSlideReach && L < DeviceLeadArc)) jB = 0;
                // a tied strain-relief loop inside a stretch laid again would lose its band: leave that end alone
                if (s.Ties != null && s.Ties.Count > 0)
                {
                    if (bridge) continue;
                    // a whole-lead ease that would run over the tie falls back to the plug's own ease: the lamp's cord to a strip socket
                    // lost its seat that way and left the boot's side on a diagonal (Conductor 2026-11-09, r3_11 allfix)
                    if (a != null && jA != jA0 && s.Ties.Any(t => t.S0 < cum[jA])) jA = jA0;
                    if (b != null && jB != jB0 && s.Ties.Any(t => t.S1 > cum[jB])) jB = jB0;
                    if (a != null && s.Ties.Any(t => t.S0 < cum[jA])) { a = null; jA = 0; bootA = P[0]; }
                    if (b != null && s.Ties.Any(t => t.S1 > cum[jB])) { b = null; jB = n - 1; bootB = P[n - 1]; }
                    if (a == null && b == null) continue;
                }
                var q = new List<V2>(n + 24);
                void Put(V2 p) { if (q.Count == 0 || V2.Dist(q[q.Count - 1], p) > 1e-6) q.Add(p); }
                void Line(V2 p0, V2 p1)
                {
                    int m = Math.Max(1, (int)Math.Ceiling(V2.Dist(p0, p1) / SeatStep));
                    for (int k = 0; k <= m; k++) Put(p0 + (p1 - p0) * ((double)k / m));
                }
                // a cubic Hermite whose handle at a fitting end is SeatStiff times longer: the cord holds the plug's axis a little way, then turns
                void Ease(V2 p0, V2 t0, V2 p1, V2 t1, bool stiff0, bool stiff1)
                {
                    double m = V2.Dist(p0, p1), m0 = stiff0 ? m * SeatStiff : m, m1 = stiff1 ? m * SeatStiff : m;
                    int c = Math.Max(2, (int)Math.Ceiling(m * 1.3 / SeatStep));
                    for (int k = 0; k <= c; k++)
                    {
                        double u = (double)k / c, u2 = u * u, u3 = u2 * u;
                        Put(p0 * (2 * u3 - 3 * u2 + 1) + t0 * (m0 * (u3 - 2 * u2 + u)) + p1 * (-2 * u3 + 3 * u2) + t1 * (m1 * (u3 - u2)));
                    }
                }
                V2 Tan(int j) => (j <= 0 ? P[1] - P[0] : j >= n - 1 ? P[n - 1] - P[n - 2] : P[j + 1] - P[j - 1]).Norm();
                // the cord holds the plug's axis straight a neck's length past the boot before the ease turns it (the slope rule reads the heading
                // over the first SlopeChord out of the boot: a cord coming in from the side turned 14 deg inside it, RIMMANDRAKE_FINISH_SLACK_TONIGHT_TWO_DECIDERS_RED_AT_CERTIFICATE),
                // never further than half the way out to where the ease rejoins the cord
                V2 neckA = bootA, neckB = bootB;
                // (not on a whole-lead ease, which runs to the far fitting's own tip: a 0.54-cell box-to-battery lead then left the box arm backwards)
                if (a != null && !bridge && jA < n - 1) neckA = bootA + a.Out * Math.Min(SeatNeck, 0.5 * Math.Max(0, Dot(P[jA] - bootA, a.Out)));
                if (b != null && !bridge && jB > 0) neckB = bootB + b.Out * Math.Min(SeatNeck, 0.5 * Math.Max(0, Dot(P[jB] - bootB, b.Out)));
                if (a != null) { Line(P[0], bootA); Line(bootA, neckA); } else Put(P[0]);
                double headCut = 0;
                if (bridge) Ease(bootA, a.Out, bootB, -b.Out, true, true);
                else
                {
                    if (a != null) Ease(neckA, a.Out, P[jA], Tan(jA), true, false);
                    headCut = Geo.Length(q) - cum[jA];
                    for (int i = jA; i <= jB; i++) Put(P[i]);
                    if (b != null) Ease(P[jB], Tan(jB), neckB, -b.Out, false, true);
                }
                if (b != null) { Line(neckB, bootB); Line(bootB, P[n - 1]); } else Put(P[n - 1]);
                if (q.Count < 2) continue;
                if (s.Ties != null && headCut != 0)
                    for (int i = 0; i < s.Ties.Count; i++) { CordTie t = s.Ties[i]; t.S0 += headCut; t.S1 += headCut; s.Ties[i] = t; }
                s.Pts = q;
            }
        }

        /// <summary>The cord (cells from this end of <paramref name="P"/>) a later pass must leave as laid when the end sits in a side-view plug: up to the
        /// plug's boot and the slope chord past it, plus a margin; 0 when the end is in no plug.</summary>
        private static double SeatedPin(LaidPiece piece, BuildOptions opt, List<V2> P, bool atStart, bool anyLength = false)
        {
            if (P == null || P.Count < 2 || (!anyLength && Geo.Length(P) < 1.0) || SeatPinOff) return 0;   // a short lead is one ease, fitting to fitting
            var stubs = new List<StubArt.Stub>();
            int fit = 0;
            StubArt.OfPiece(piece, opt, stubs, ref fit);
            V2 tip = atStart ? P[0] : P[P.Count - 1];
            foreach (StubArt.Stub st in stubs)
            {
                if (st.Kind != "plug" && st.Kind != "wall plug") continue;
                V2 d = tip - st.T;
                double al = Dot(d, st.U), lat = Math.Abs(Dot(d, st.U.Perp));
                if (lat >= 0.03 || al <= -0.6 || al >= 0.03) continue;
                return V2.Dist(tip, st.T) + CordEndAudit.SlopeChord + SeatPinMargin;
            }
            return 0;
        }
        private const double SeatPinMargin = 0.06;
        private static readonly bool SeatPinOff = Environment.GetEnvironmentVariable("GSS_SEATPIN_OFF") == "1";

        /// <summary>The census reads the cord the live-end lay is handed (SelfTest/LiveEndCensus.cs); never set in game.</summary>
        internal static bool LiveEndLayOff;

        private static List<CordTie> FlipTies(List<CordTie> ties, double L)
        {
            if (ties == null) return null;
            var o = new List<CordTie>(ties.Count);
            foreach (CordTie t in ties) { CordTie x = t; x.S0 = L - t.S1; x.S1 = L - t.S0; o.Add(x); }
            return o;
        }

        /// <summary>Every live cut end of the piece is laid by <see cref="CordLiveEnd.Lay"/>, last, on the cord as every other pass left it: the straight
        /// run out of the conduit end, its join to the cord, the whip's joint (WhipA / WhipB are set here, on the final points). A dead end keeps
        /// its limp curl. Replaces the live-join easing and its tuned constants (RIMMANDRAKE_INVENT_SLACK_LIVE_END_GREEN_BY_THIN_MARGIN).</summary>
        /// <summary>The builder's declared limit on a strand's length, the one rule on how long a cord may be (the fuzz holds every strand to it,
        /// and the live-end lay grows a cord no further): a loop or heap is spliced in only while the cord stays within 1.25 x the slack target (at
        /// most PathLen + MaxExtra); the broad lateral excursions are not charged to that budget (each a bump of amplitude up to Cap x 1.1, its extra
        /// arc at most twice that, round(L / 2.6) of them); end work after that (overruns under art and faces, limp curls, knot loops, the live
        /// end's join) is allowed 3 cells.</summary>
        internal static double LengthLimit(double pathLen, LayParams lay)
        {
            int nb = Math.Max(1, (int)Math.Round(pathLen / Math.Max(2.6, lay.ExcursionHi)));
            return 1.25 * (pathLen + lay.MaxExtra) + nb * 2 * lay.Cap * 1.1 + 3.0;
        }

        /// <summary>Where the join of a cord's end may lie (a live cut end's, a fitted end's): on open floor, off every fitting the cord does not
        /// end at (off: SlackClear, the slack lobe's own rule); under its own machine only on its way out (CordLiveEnd.Site.OnFar: the art hides
        /// what lies under it, the bend bar's own "hidden").</summary>
        private static Func<V2, bool> EndGround(CordWorld w, List<MachineInfo> own, Func<V2, bool> off) => q =>
        {
            Cell c = q.Floor;
            if (!w.IsWalkable(c) || w.IsFurniture(c)) return own.Any(m => m.Contains(c));
            if (off != null && !off(q)) return false;
            if (w.IsDoor(c)) return true;      // (through a doorway only on the end's own line: CordLiveEnd.Site.Door)
            if (w.Clearance(q) >= LayParams.RC) return true;
            // close to something: clear only when that is the cord's own machine (it plugs into it)
            for (int dx = -1; dx <= 1; dx++)
                for (int dz = -1; dz <= 1; dz++)
                {
                    var n = new Cell(c.X + dx, c.Z + dz);
                    if (w.IsWalkable(n) || CordShapeAudit.RectDist(n.X, n.Z, 1, 1, q) >= LayParams.RC) continue;
                    if (!own.Any(m => m.Contains(n))) return false;
                }
            return true;
        };

        /// <summary>The stub a cord's end at this node goes into, when the node's fitting has one the piece's own decals do not carry: a junction
        /// box's arm (the arm along this cord, its tip BoxArm out from the node's point whichever way the art is turned), a power switch's four.</summary>
        private static void NodeStubs(CordWorld w, CordGraph g, CordEdge e, bool atA, CordNode nd, BuildOptions opt, List<StubArt.Stub> o)
        {
            // a heap's port (a Junctions heap: the nearest of its boxes' free arms, EndPose's own pick; a strip heap's plug is the piece's decal)
            if (nd.Type == NodeType.Tangle && nd.Cells != null && opt.PileFor(nd.Cell) != PileArt.Strips)
            {
                List<PilePort> ports = PortsOf(PileConnectors(w, nd, opt, true, IncidentEnds(g, atA ? e.A : e.B).Count));
                if (ports.Count == 0) return;
                PilePort q = EntryPort(ports, atA ? e.PA : e.PB);
                o.Add(new StubArt.Stub { Kind = "heap port", T = q.Tip, U = q.Out.Norm(), Fitting = atA ? -1 : -2 });
                return;
            }
            if (nd.Type == NodeType.Junction && opt.PileFor(nd.Cell) != PileArt.Strips)
            {
                V2 a = ArmDir(g, e, atA);
                o.Add(new StubArt.Stub { Kind = "box", T = nd.Pos + a * (StubArt.BoxArm * JunctionScale), U = a, Fitting = atA ? -1 : -2 });
            }
            else if (nd.IsMachine && nd.Machine != null && nd.Machine.SidePorts)
            {
                V2 c = new V2(nd.Machine.X0 + 0.5, nd.Machine.Z0 + 0.5);
                foreach (V2 u in SwitchStubs.Dirs) o.Add(new StubArt.Stub { Kind = "switch", T = c + u * CordEndAudit.SwitchStubTip, U = u, Fitting = atA ? -1 : -2 });
            }
        }

        /// <summary>The stub a strand's end goes into (null: none): the graph's own for a box arm, a switch stub or a heap port (the one whose
        /// line the end lies on: a cord that fell back to its planned line ends on the box's middle, on every arm's line and near no tip); else
        /// the one the rule reads the end at, among the piece's own decals (a plug's boot, a wall plate, a device box). Null: the piece has no stub.</summary>
        /// <summary>The last pass on an edge's laid strands (<see cref="CordShape.Unkink"/>): a kink where a pinned end run meets the shaped cord is rounded on the cord's
        /// own ground (walkable, no door, furniture or other machine; a cell the cord already lay on stays allowed). The end runs never move: a cut end's live run, limp
        /// curl and whipping tail (<see cref="CutPin"/>, WhipA/WhipB), a plug's seat (<see cref="SeatedPin"/>), a fitting's stub run, and <see cref="FairPin"/> at every
        /// other end. The owner's walk of 2026-11-22 (station 3): RIMMANDRAKE_SMOOTH_SLACK_GROUND_CORD_KINKS_AT_STATION_THREE.</summary>
        private static void UnkinkPiece(CordWorld w, CordGraph g, CordEdge e, LaidPiece piece, CordNode na, CordNode nb, BuildOptions opt, Func<Cell, bool> isLive)
        {
            if (!opt.Lay.FairBends || UnkinkOff) return;
            List<MachineInfo> own = CordShapeAudit.OwnMachines(w, piece.EndA, piece.EndB);
            List<MachineInfo> near = null;
            // a door or furniture cell the strand already lies on stays allowed (the cord goes through a doorway); an unwalkable cell never
            HashSet<Cell> crossed = null;
            Func<V2, bool> ok = q =>
            {
                Cell c = q.Floor;
                if (!w.IsWalkable(c)) return false;
                if (w.IsDoor(c) || w.IsFurniture(c))
                {
                    if (crossed == null) { crossed = new HashSet<Cell>(); foreach (CordStrand s in piece.Strands) if (s.Pts != null) foreach (V2 p in s.Pts) crossed.Add(p.Floor); }
                    if (!crossed.Contains(c)) return false;
                }
                if (near == null)
                {
                    // the machines round the piece, read once: a blend reaches at most UnkinkFar past a kink
                    double x0 = double.MaxValue, z0 = double.MaxValue, x1 = double.MinValue, z1 = double.MinValue;
                    foreach (CordStrand s in piece.Strands) if (s.Pts != null) foreach (V2 p in s.Pts) { x0 = Math.Min(x0, p.X); z0 = Math.Min(z0, p.Z); x1 = Math.Max(x1, p.X); z1 = Math.Max(z1, p.Z); }
                    near = w.Machines.Where(m => !own.Contains(m) && m.X0 <= x1 + 3 && m.X0 + m.W >= x0 - 3 && m.Z0 <= z1 + 3 && m.Z0 + m.H >= z0 - 3).ToList();
                }
                foreach (MachineInfo m in near) if (m.Contains(c)) return false;
                return true;
            };
            Func<CordStrand, bool, StubArt.Stub> stubOf = null;
            bool stubRead = false;
            double Keep(CordStrand s, bool atStart)
            {
                CordNode nd = atStart ? na : nb;
                // a plug's seat keeps exactly the plug's own run and the slope rule's chord past it (CordEndAudit.SlopeChord), not the shaping passes'
                // margin: the lamp-plug kinks the region sweep left lay 0.03-0.08 cell past the chord, inside that margin
                double seat = SeatedPin(piece, opt, s.Pts, atStart, anyLength: true);
                double k = (atStart ? s.DiveA : s.DiveB) ? Math.Max(FairPin(nd, isLive), seat - SeatPinMargin)
                    : nd.Type == NodeType.Terminal && !nd.Seam ? CutPin(nd, isLive)
                    : seat > 0 ? seat - SeatPinMargin : FairPin(nd, isLive);
                int whip = atStart ? s.WhipA : s.WhipB;
                if (whip > 0)
                {
                    double[] cum = Geo.CumLen(s.Pts);
                    int i = Math.Min(s.Pts.Count - 1, whip);
                    k = Math.Max(k, atStart ? cum[i] : cum[cum.Length - 1] - cum[cum.Length - 1 - i]);
                }
                // the run under the cord's own machine (its slide under the footprint, its lead under the art) and UnderMachineKeep past where it comes out
                if (seat <= 0 && nd.IsMachine && nd.Machine != null && s.Pts.Count > 1)
                {
                    double[] cum = Geo.CumLen(s.Pts);
                    int n = s.Pts.Count, last = -1;
                    for (int i = 0; i < n; i++) if (nd.Machine.Contains((atStart ? s.Pts[i] : s.Pts[n - 1 - i]).Floor)) last = i;
                    if (last >= 0) k = Math.Max(k, (atStart ? cum[last] : cum[n - 1] - cum[n - 1 - last]) + UnderMachineKeep);
                }
                if (!stubRead) { stubOf = StubPicker(w, g, e, piece, na, nb, opt); stubRead = true; }
                if (stubOf != null)
                {
                    StubArt.Stub st = stubOf(s, atStart);
                    // the stub's own run and the slope rule's chord past its tip (StubRun, its sample of margin each side included)
                    if (st != null) k = Math.Max(k, StubRun(atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1], st));
                }
                return k;
            }
            // the first strand's twin shapes too: the twin pass may draw one of them in its place (PartTwins)
            if (piece.TwinPts != null && piece.Strands.Count > 0 && !piece.Strands[0].Lifted && !piece.Strands[0].OverFace)
                for (int t = 0; t < piece.TwinPts.Length; t++)
                {
                    if (piece.TwinPts[t] == null || piece.TwinPts[t].Count < 6 || CordShapeAudit.Kinks(piece.TwinPts[t], piece.TwinTies[t]).Count == 0) continue;
                    CordStrand tw = piece.Strands[0].With(piece.TwinPts[t], piece.TwinTies[t] == null ? null : new List<CordTie>(piece.TwinTies[t]));
                    List<V2> twLine = null;
                    piece.TwinPts[t] = CordShape.Unkink(tw.Pts, ok, tw.Ties, Keep(tw, true), Keep(tw, false), Q => StrandFaults(w, e, piece, tw.With(Q), 0, ref twLine, kinks: false));
                    piece.TwinTies[t] = tw.Ties;   // the unkinked shape's own tied loops (Unkink moves them as it lengthens the cord)
                }
            List<V2> line = null;
            for (int si = 0; si < piece.Strands.Count; si++)
            {
                CordStrand s = piece.Strands[si];
                if (s.Lifted || s.OverFace || s.Pts == null || s.Pts.Count < 6 || CordShapeAudit.Kinks(s.Pts, s.Ties).Count == 0) continue;
                int sIdx = si;
                // a blend adds no fault the draws count (a bend, a lead drawn under the slack bar, a first strand that no longer strays off its conduit):
                // a rounding that shortened a lead under the bar sent 138 more edges of the slice check's re-lay to redraw
                List<V2> q = CordShape.Unkink(s.Pts, ok, s.Ties, Keep(s, true), Keep(s, false), Q => StrandFaults(w, e, piece, s.With(Q), sIdx, ref line, kinks: false));
                if (!ReferenceEquals(q, s.Pts)) { s.Pts = q; s.Lay += "+unkink"; }
            }
        }

        /// <summary>The cord <see cref="UnkinkPiece"/> keeps past where it comes out from under its own machine: the slide-under's diagonal approach (CordSlideUnderChecks), cells.</summary>
        private const double UnderMachineKeep = 0.3;

        /// <summary>Selftest only: the builder before <see cref="UnkinkPiece"/>, for the red run of its check.</summary>
        internal static bool UnkinkOff;

        private static Func<CordStrand, bool, StubArt.Stub> StubPicker(CordWorld w, CordGraph g, CordEdge e, LaidPiece piece, CordNode na, CordNode nb, BuildOptions opt)
        {
            var stubs = new List<StubArt.Stub>();
            int fit = 0;
            StubArt.OfPiece(piece, opt, stubs, ref fit);
            var stubsA = new List<StubArt.Stub>();
            var stubsB = new List<StubArt.Stub>();
            NodeStubs(w, g, e, true, na, opt, stubsA);
            NodeStubs(w, g, e, false, nb, opt, stubsB);
            stubs.AddRange(stubsA);
            stubs.AddRange(stubsB);
            if (stubs.Count == 0) return null;
            return (s, atStart) =>
            {
                V2 end = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1], next = atStart ? s.Pts[1] : s.Pts[s.Pts.Count - 2];
                StubArt.Stub best = null;
                foreach (StubArt.Stub c in atStart ? stubsA : stubsB)
                    if (StubRun(end, c) > 0 && (best == null || Dot(next - end, c.U) > Dot(next - end, best.U))) best = c;
                if (best != null && (atStart ? stubsA : stubsB).Count == 1) return best;
                return best ?? StubJoins.StubFor(stubs, s.Pts, atStart, out V2 _, out V2 _);
            };
        }

        /// <summary>Whether a strand's end holds the stub rule at <paramref name="st"/> as the rule itself reads it (StubJoins: on the stub's tip
        /// within PosMax, the cord's heading there within <paramref name="deg"/> of the stub).</summary>
        /// <summary>A cord leaves a wall plug (or the outlet that carries one) straight out of it, to this many degrees where its boot ends (the owner, 2026-11-23: "the cord
        /// that does not come out stright so it doesn't look aligned with the wall plug"). 3: over the slope rule's chord the cord's middle then strays half a screen pixel.</summary>
        internal const double WallPlugMaxDeg = 3;
        /// <summary>The cord (cells) at a dive's wall plug an unforced kink counts as the plug's own: its run and the ease past it.</summary>
        private const double KinkedEnd = 1.0;
        private static bool IsWallFitting(StubArt.Stub st) => st.Kind == "wall plug" || st.Kind == "wall outlet";
        /// <summary>What a fitted end is laid to: half the slope rule, a wall plug's end to <see cref="WallPlugMaxDeg"/>.</summary>
        private static double FitTol(StubArt.Stub st) => IsWallFitting(st) ? Math.Min(WallPlugMaxDeg, CordEndAudit.SlopeMaxDeg / 2) : CordEndAudit.SlopeMaxDeg / 2;

        private static bool OnStub(List<V2> P, bool atStart, StubArt.Stub st, double deg)
        {
            V2 e = atStart ? P[0] : P[P.Count - 1];
            if (!StubJoins.Nearest(P, atStart, st.T, V2.Dist(e, st.T) + 0.5, out V2 q, out V2 h, out double dd)) return false;
            return dd <= CordEndAudit.PosMax && Math.Acos(Math.Max(-1, Math.Min(1, Dot(h, st.U)))) * 180 / Math.PI <= deg;
        }

        /// <summary>The straight run a cord's end keeps at its stub: from the end inside the fitting out past the stub's tip, the slope rule's
        /// chord and a sample each side of it. 0: the end is not on the stub's line.</summary>
        private static double StubRun(V2 end, StubArt.Stub st)
        {
            V2 d = end - st.T;
            double along = Dot(d, st.U), lat = Math.Abs(d.X * st.U.Z - d.Z * st.U.X);
            return along > 0 || lat > CordEndAudit.PosMax / 2 ? 0 : -along + CordEndAudit.SlopeChord + 2 * CordLiveEnd.Step;
        }

        /// <summary>Whether a point lies on a stub's own straight run (within a sample of its line, from inside the fitting to the run's end).</summary>
        private static bool OnRun(V2 q, StubArt.Stub st, double runLen)
        {
            V2 d = q - st.T;
            return Math.Abs(d.X * st.U.Z - d.Z * st.U.X) <= CordLiveEnd.Step && Dot(d, st.U) <= CordEndAudit.SlopeChord + 3 * CordLiveEnd.Step;
        }

        /// <summary>RIMMANDRAKE_FIX_GSS_BOX_ARMS_OFF_SLOPE_IN_CROWDS (in-game visit 1, the owner's review map: 19 of 399 joins off slope): every
        /// cord end at a stub leaves it on its line and slope. One lay for every fitting, the live cut end's own (CordLiveEnd.Fit): the stub's
        /// straight run, joined to the cord as laid by the least-disturbing round join. Each fitting had its own way to hold its end (a pin the
        /// fairing kept, a straight bit the approach asked for, a plug's ease) and every later pass could bend it again: this runs last, on the
        /// cord as finally laid, and reads the end with the rule's own reading. A cord that already holds the rule with half its slope to
        /// spare is left alone; one with no room for a join keeps its lay.</summary>
        internal static void FitEnds(CordWorld w, CordGraph g, CordEdge e, LaidPiece piece, CordNode na, CordNode nb, Func<Cell, bool> isLive, BuildOptions opt, Func<V2, bool> off = null)
        {
            if (FitEndsOff) return;
            if (FitProf != null)
            {
                long t0 = System.Diagnostics.Stopwatch.GetTimestamp();
                Action<double, string> prof = FitProf;
                FitProf = null;
                try { FitEnds(w, g, e, piece, na, nb, isLive, opt, off); }
                finally { FitProf = prof; }
                prof((System.Diagnostics.Stopwatch.GetTimestamp() - t0) * 1000.0 / System.Diagnostics.Stopwatch.Frequency, piece.EndA + "|" + piece.EndB + " " + string.Join(" ; ", piece.Strands.Select(x => x.Lay)));
                return;
            }
            Func<CordStrand, bool, StubArt.Stub> Pick = StubPicker(w, g, e, piece, na, nb, opt);
            if (Pick == null) return;
            bool cutA = na.Type == NodeType.Terminal && !na.Seam, cutB = nb.Type == NodeType.Terminal && !nb.Seam;
            // the cord's own machines: the ones it plugs into, and the one a device stub's run goes under. (By the ends' names a machine merely
            // hooked at a junction's cell counted too, and a cord between two boxes was laid under it.)
            var own = new List<MachineInfo>();
            foreach (CordNode nd in new[] { na, nb })
            {
                if (nd.IsMachine && nd.Machine != null) own.Add(nd.Machine);
                else if (nd.Type == NodeType.StubDevice) foreach (MachineInfo m in w.Machines) if (m.Contains(nd.Buried)) own.Add(m);
            }
            Func<V2, bool> clear = EndGround(w, own, off), ownClear = OwnBoxClear(g, e, opt);
            foreach (CordStrand s in piece.Strands)
            {
                if (s.Pts == null || s.Pts.Count < 3 || s.OverFace || s.Lifted) continue;
                // (a dive's end last: the fit of the other end may join as near as the plug's boot, and the plug's own ease then mends it)
                foreach (bool atStart in s.DiveB && !s.DiveA ? new[] { true, false } : new[] { false, true })
                {
                    bool dive = atStart ? s.DiveA : s.DiveB;
                    if (!dive && (atStart ? cutA : cutB)) continue;
                    if (!dive && UnderOwnMachine(atStart ? na : nb, atStart ? nb : na)) continue;
                    StubArt.Stub st = Pick(s, atStart);
                    // a dive's end holds its slope by its own lay (the overrun, the seated plug); it is laid again only where that broke the rule
                    // (a wall plug's or outlet's to FitTol: a dive's ease off its short neck left the plug at 3-9 degrees, WallPlugChecks;
                    // and where its ease turns sharp past the plug: the seat's own slope keeps Unkink off it)
                    int EndKinks(List<V2> q) => CordShapeAudit.Kinks(q).Count(a => (atStart ? a : Geo.Length(q) - a) < KinkedEnd && CordShapeAudit.KinkWhy(w, piece.EndA, piece.EndB, q, a) == "unforced");
                    int kinked = st != null && (s.DiveA || s.DiveB) && (IsWallFitting(st) || st.Kind == "strip plug") ? EndKinks(s.Pts) : 0;
                    if (dive && st != null && kinked == 0 && OnStub(s.Pts, atStart, st, IsWallFitting(st) ? FitTol(st) : CordEndAudit.SlopeMaxDeg)) continue;
                    // (a cord that comes back over its own box after leaving it is laid again from past where it does)
                    if (st == null || (kinked == 0 && OnStub(s.Pts, atStart, st, FitTol(st)) && s.Pts.All(ownClear))) continue;
                    double runLen = StubRun(atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1], st);
                    if (runLen <= 0) continue;
                    // the far end's own: a live cut end's run, tail and the window its pinch bar reads; a dead end's limp curl; a dive's
                    // stiff bit; a fitting's own run at its stub
                    bool farCut = atStart ? cutB : cutA, farDive = atStart ? s.DiveB : s.DiveA;
                    int farWhip = atStart ? s.WhipB : s.WhipA;
                    double keep = CordLiveEnd.FitOff;
                    if (farDive) keep = CordLiveEnd.FarKeep;
                    else if (farCut)
                        keep = Math.Max(CutKeep, farWhip > 0 ? Geo.Length(atStart ? s.Pts.GetRange(s.Pts.Count - farWhip, farWhip) : s.Pts.GetRange(0, farWhip)) + 0.4 + 2 * CordLiveEnd.Step : 0);
                    else
                    {
                        StubArt.Stub fs = Pick(s, !atStart);
                        if (fs != null) keep = Math.Max(keep, StubRun(atStart ? s.Pts[s.Pts.Count - 1] : s.Pts[0], fs));
                    }
                    List<V2> P = atStart ? Enumerable.Reverse(s.Pts).ToList() : new List<V2>(s.Pts);
                    List<CordTie> ties = atStart ? FlipTies(s.Ties, Geo.Length(P)) : s.Ties;
                    List<V2> Native(List<V2> q) => atStart ? Enumerable.Reverse(q).ToList() : q;
                    List<CordTie> NativeTies(List<V2> q, List<CordTie> t) => atStart ? FlipTies(t, Geo.Length(q)) : t;
                    CordNode far = atStart ? nb : na;
                    var site = new CordLiveEnd.Site
                    {
                        // the stub's own run is the fitting: it lies where the fitting does (a box against a wall, a device box at its machine's face)
                        Clear = q => OnRun(q, st, runLen) || clear(q),
                        MaxLen = LengthLimit(piece.PathLen, opt.Lay),
                        OnFar = farCut || farDive ? (Func<V2, bool>)null
                            : far.IsMachine && far.Machine != null ? (q => far.Machine.Contains(q.Floor))
                            : (q => V2.Dist(q, far.Pos) < BoxKeepOff),
                        Bends = (q, t) => { List<V2> n = Native(q); int k = 0; foreach (CordShapeAudit.Bend b in CordShapeAudit.Bends(n, NativeTies(q, t))) if (CordShapeAudit.Why(w, piece.EndA, piece.EndB, n, b) == "unforced") k++; return k; },
                        Kinks = (q, t) => CordShape.Kinks(q).Count,
                        Door = q => w.IsDoor(q.Floor),
                        DoorReturns = q => { CordShape.RingReturns(w, q, out int atDoor); return atDoor; }
                    };
                    // the unforced bends whose sharpest point lies past arc `from` (of P, which runs toward the stub), as the bar classes them
                    int BendsPast(List<V2> q, List<CordTie> t, double from)
                    {
                        List<V2> n = Native(q);
                        double Lq = Geo.Length(q);
                        return CordShapeAudit.Bends(n, NativeTies(q, t)).Count(b => (atStart ? Lq - b.S : b.S) >= from && CordShapeAudit.Why(w, piece.EndA, piece.EndB, n, b) == "unforced");
                    }
                    string why = null;
                    if (FitTrace) CordLiveEnd.FitWhy = x => why = x;
                    List<V2> FitTo(bool unkink) => CordLiveEnd.Fit(P, -st.U, runLen, site, ties, keep, q => OnStub(Native(q), atStart, st, FitTol(st)) && q.All(x => OnRun(x, st, runLen) || ownClear(x))
                        && (!unkink || EndKinks(Native(q)) < kinked), out double _);
                    List<V2> R = (s.DiveA || s.DiveB) && (IsWallFitting(st) || kinked > 0) ? EasePast(P, -st.U, runLen, ties, keep, site, q => OnStub(Native(q), atStart, st, FitTol(st)) && q.All(x => OnRun(x, st, runLen) || ownClear(x))
                        && EndKinks(Native(q)) <= Math.Max(0, kinked - 1), BendsPast) : null;
                    bool eased = R != null;
                    if (!eased) R = FitTo(kinked > 0);
                    if (R == null && kinked > 0)
                    {
                        // no round join here: the slope alone, or the cord as it is
                        if (OnStub(s.Pts, atStart, st, FitTol(st)) && (dive || s.Pts.All(ownClear))) { CordLiveEnd.FitWhy = null; continue; }
                        R = FitTo(false);
                    }
                    CordLiveEnd.FitWhy = null;
                    if (R == null)
                    {
                        // two fittings nearer each other than their two straight runs (a strip's plug and a wall plug in one cell): no cord
                        // between them is straighter at both than the straight from one to the other. Taken where both stubs' rule then
                        // holds as the rule itself reads it
                        StubArt.Stub fs2 = farCut || farDive ? null : Pick(s, !atStart);
                        if (fs2 != null && dive && st.Kind == "wall plug" && SlidePlug(piece, s, atStart, st, fs2)) { s.Lay += "+slid"; continue; }
                        if (fs2 != null)
                        {
                            V2 e0 = s.Pts[0], e1 = s.Pts[s.Pts.Count - 1];
                            int sn = Math.Max(2, (int)Math.Ceiling(V2.Dist(e0, e1) / CordLiveEnd.Step));
                            var line = new List<V2>(sn + 1);
                            for (int k = 0; k <= sn; k++) line.Add(e0 + (e1 - e0) * (k / (double)sn));
                            if ((s.Ties == null || s.Ties.Count == 0) && line.All(q => clear(q) || OnRun(q, st, runLen) || OnRun(q, fs2, runLen))
                                && OnStub(line, atStart, st, CordEndAudit.SlopeMaxDeg) && OnStub(line, !atStart, fs2, CordEndAudit.SlopeMaxDeg))
                            {
                                s.Pts = line;
                                s.Lay += "+straight";
                                continue;
                            }
                        }
                        s.Lay += "+nofit" + (why == null ? "" : " (" + why + ")");
                        continue;
                    }
                    s.Pts = Native(R);
                    s.Ties = ties == null || ties.Count == 0 ? null : NativeTies(R, ties);
                    s.Lay += eased ? "+ease" : "+fit";
                }
            }
        }

        /// <summary>The least change that brings a cord straight out of its plug: the plug's straight run, then one cubic back onto the cord as laid, the nearest join that
        /// holds. (The round joins of <see cref="CordLiveEnd.Fit"/> start at radius 0.7 and turn a loop to lose 5 degrees of slant.) P runs toward the plug. Null: none holds.</summary>
        private static List<V2> EasePast(List<V2> P, V2 into, double runLen, List<CordTie> ties, double keep, CordLiveEnd.Site site, Func<List<V2>, bool> holds,
            Func<List<V2>, List<CordTie>, double, int> bendsPast)
        {
            double[] cum = Geo.CumLen(P);
            double L = cum[P.Count - 1], tieEnd = ties != null && ties.Count > 0 ? ties.Max(t => t.S1) + 0.1 : 0;
            V2 o = into.Norm(), T = P[P.Count - 1], A = T - o * runLen;
            int runN = Math.Max(2, (int)Math.Ceiling(runLen / SeatStep));
            int bends = -1, kinks = 0;
            foreach (double back in new[] { 0.25, 0.35, 0.5, 0.65, 0.8, 1.0, 1.3, 1.6 })
            {
                double at = L - runLen - back;
                if (at < Math.Max(keep, tieEnd)) break;
                int j = Array.FindIndex(cum, c => c >= at);
                if (j < 1) break;
                V2 tan = (P[Math.Min(P.Count - 1, j + 1)] - P[j - 1]).Norm();
                double m = V2.Dist(P[j], A);
                if (m < 0.1) continue;
                foreach (double k0 in new[] { 1.0, 0.7, 1.4, 2.0 })
                    foreach (double k1 in new[] { 1.0, 1.6, 2.2 })
                    {
                        var q = P.GetRange(0, j + 1);
                        int c = Math.Max(4, (int)Math.Ceiling(m * 1.4 / SeatStep));
                        bool clear = true;
                        for (int k = 1; k <= c && clear; k++)
                        {
                            double t = (double)k / c, t2 = t * t, t3 = t2 * t;
                            V2 x = P[j] * (2 * t3 - 3 * t2 + 1) + tan * (m * k0 * (t3 - 2 * t2 + t)) + A * (-2 * t3 + 3 * t2) + o * (m * k1 * (t3 - t2));
                            clear = site.Clear(x);
                            q.Add(x);
                        }
                        if (!clear) continue;
                        for (int k = 1; k <= runN; k++) q.Add(A + (T - A) * (k / (double)runN));
                        if (Geo.Length(q) > L + 0.6 || !holds(q) || StubJoins.MinRadius(q.GetRange(Math.Max(0, j - 2), q.Count - Math.Max(0, j - 2))) < StubJoins.MinBendR) continue;
                        if (bends < 0) { bends = site.Bends(P, ties); kinks = site.Kinks(P, ties); }
                        if (site.Bends(q, ties) > bends || site.Kinks(q, ties) > kinks) continue;
                        // (and none of the bar's sharp turns from a bend's arc before the join to the plug: an ease that only lost the dive's kink kept its
                        // 91-95 degree turn within 0.65 cell, the count above unchanged, in 156 of WallPlugChecks' ends)
                        if (bendsPast(q, ties, at - CordShapeAudit.BendArc) > 0) continue;
                        return q;
                    }
            }
            return null;
        }

        /// <summary>How far (cells) a dive's wall plug may slide along its wall, with its outlet, onto the line of the strip socket it faces.</summary>
        private const double PlugSlide = 0.1;
        /// <summary>How far askew (degrees) the strip it faces may stand: the arc takes the turn, held to both ends' own rules.</summary>
        private const double PlugLean = 20;

        /// <summary>A dive's wall plug facing a strip plug nearer than their two straight runs, a little off its line (the strip's sockets stand where the art has them, the
        /// strip a few degrees askew): the plug and its outlet slide along the wall until the two boots lie on the bisector of their ways out, and the cord between is one arc
        /// (the straight, when they face square). Slanted from one to the other it left the plug at 5-7 degrees and 0.03 cell off its line, in 74 of WallPlugChecks' 3088
        /// cords. False, and nothing moved: they do not face each other, lie too far off one line, or the arc breaks either end's rule.</summary>
        private static bool SlidePlug(LaidPiece piece, CordStrand s, bool atStart, StubArt.Stub plug, StubArt.Stub other)
        {
            if (plug.Decal < 0 || (s.Ties != null && s.Ties.Count > 0) || piece.Strands.Count > piece.Dives + 1) return false;
            V2 u = plug.U, across = u.Perp, d = other.T - plug.T;
            double lean = Math.Atan2(u.X * -other.U.Z - u.Z * -other.U.X, -Dot(u, other.U));
            double fwd = Dot(d, u);
            if (Math.Abs(lean) > PlugLean * Math.PI / 180 || fwd <= 0.02) return false;
            // (the part of the gap held on the plug's own axis before the arc: a strip far askew takes its turn at its own end)
            foreach (double held in new[] { 0.0, 0.3, 0.5 })
                if (SlidePlug(piece, s, atStart, plug, other, held * fwd, lean)) return true;
            return false;
        }

        private static bool SlidePlug(LaidPiece piece, CordStrand s, bool atStart, StubArt.Stub plug, StubArt.Stub other, double held, double lean)
        {
            V2 u = plug.U, across = u.Perp, d = other.T - plug.T;
            double fwd = Dot(d, u) - held;
            double shift = Dot(d, across) - fwd * Math.Tan(lean / 2) * (Dot(CordEndAudit.Rot(u, Math.PI / 2), across) > 0 ? 1 : -1);
            if (Math.Abs(shift) > PlugSlide) return false;
            V2 move = across * shift, boot = plug.T + move, arc = boot + u * held;
            V2 tip = (atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1]), end = atStart ? s.Pts[s.Pts.Count - 1] : s.Pts[0];
            tip = boot + u * Dot(tip - plug.T, u);
            V2 far = other.T + other.U * Dot(end - other.T, other.U);
            CordDecal pd = piece.Decals[plug.Decal];
            int oi = -1;
            for (int i = 0; i < piece.Decals.Count; i++)
                if (piece.Decals[i].Kind == DecalKind.WallOutlet && V2.Dist(piece.Decals[i].Pos, pd.Pos) < 0.6 && Math.Abs(Dot(piece.Decals[i].Pos - pd.Pos, across)) < 0.1
                    && (oi < 0 || V2.Dist(piece.Decals[i].Pos, pd.Pos) < V2.Dist(piece.Decals[oi].Pos, pd.Pos))) oi = i;
            if (oi < 0) return false;
            var line = new List<V2>();
            void Straight(V2 p0, V2 p1)
            {
                int n = Math.Max(1, (int)Math.Ceiling(V2.Dist(p0, p1) / SeatStep));
                for (int k = line.Count == 0 ? 0 : 1; k <= n; k++) line.Add(p0 + (p1 - p0) * (k / (double)n));
            }
            Straight(tip, boot);
            if (held > 0) Straight(boot, arc);
            double m = V2.Dist(arc, other.T);
            int c = Math.Max(4, (int)Math.Ceiling(m / 0.02));
            for (int k = 1; k <= c; k++)
            {
                double t = (double)k / c, t2 = t * t, t3 = t2 * t;
                line.Add(arc * (2 * t3 - 3 * t2 + 1) + u * (m * (t3 - 2 * t2 + t)) + other.T * (-2 * t3 + 3 * t2) - other.U * (m * (t3 - t2)));
            }
            if (Dot(other.T - far, other.U) > 1e-3) Straight(other.T, far);
            if (!atStart) line.Reverse();
            var moved = new StubArt.Stub { Kind = plug.Kind, Piece = plug.Piece, T = boot, U = u, Fitting = plug.Fitting, Decal = plug.Decal };
            if (!OnStub(line, atStart, moved, WallPlugMaxDeg) || !OnStub(line, !atStart, other, CordEndAudit.SlopeMaxDeg / 2)) return false;
            CordDecal od = piece.Decals[oi];
            pd.Pos = pd.Pos + move; od.Pos = od.Pos + move;
            piece.Decals[plug.Decal] = pd; piece.Decals[oi] = od;
            s.Pts = line;
            return true;
        }

        /// <summary>The census reads the cords as handed (CordLiveEnd's LiveEndLayOff twin for the fitted ends).</summary>
        internal static bool FitEndsOff;
        /// <summary>Diagnostics only (SceneDump): a strand with no fitted join carries the reason in its Lay.</summary>
        internal static bool FitTrace;
        /// <summary>Diagnostics only: each call's milliseconds and what it laid. Null in the game.</summary>
        [ThreadStatic] internal static Action<double, string> FitProf;

        internal static void LiveEnds(CordWorld w, LaidPiece piece, CordNode na, CordNode nb, Func<Cell, bool> isLive, BuildOptions opt, Func<V2, bool> off = null,
                                      Func<CordStrand, bool, StubArt.Stub> farStub = null)
        {
            if (LiveEndLayOff) return;
            bool cutA = na.Type == NodeType.Terminal && !na.Seam, cutB = nb.Type == NodeType.Terminal && !nb.Seam;
            bool liveA = cutA && isLive(na.Cell), liveB = cutB && isLive(nb.Cell);
            if (!liveA && !liveB) return;
            List<MachineInfo> own = CordShapeAudit.OwnMachines(w, piece.EndA, piece.EndB);
            Func<V2, bool> Clear = EndGround(w, own, off);
            foreach (CordStrand s in piece.Strands)
            {
                if (s.Pts == null || s.Pts.Count < 3 || s.OverFace || s.Lifted) continue;
                foreach (bool atStart in new[] { false, true })
                {
                    if (!(atStart ? liveA : liveB) || (atStart ? s.DiveA : s.DiveB)) continue;
                    CordNode nd = atStart ? na : nb;
                    bool farLive = atStart ? liveB : liveA, farCutEnd = atStart ? cutB : cutA, farDive = atStart ? s.DiveB : s.DiveA;
                    // the far end's own: a fitting's stiff bit, a dead end's limp curl (CutKeep); a live far end shares the cord by halves
                    // (a plug's own boot, and the cord under its machine's art, are the fitting: the stiff bit starts where the cord leaves the boot)
                    double farOff = farDive ? CordLiveEnd.FarKeep : farCutEnd && !farLive ? CutKeep
                        : Math.Max(CordLiveEnd.FitOff, SeatedPin(piece, opt, s.Pts, !atStart, anyLength: true));
                    List<V2> P = atStart ? Enumerable.Reverse(s.Pts).ToList() : new List<V2>(s.Pts);
                    List<CordTie> ties = atStart ? FlipTies(s.Ties, Geo.Length(P)) : s.Ties;
                    // the cord bars are read on the strand the way it is stored (its ends' names in order)
                    List<V2> Native(List<V2> q) => atStart ? Enumerable.Reverse(q).ToList() : q;
                    List<CordTie> NativeTies(List<V2> q, List<CordTie> t) => atStart ? FlipTies(t, Geo.Length(q)) : t;
                    CordNode far = atStart ? nb : na;
                    var site = new CordLiveEnd.Site
                    {
                        Clear = Clear,
                        MaxLen = LengthLimit(piece.PathLen, opt.Lay),
                        // the far fitting's body: a machine's footprint; a box, plate, strip or heap within BoxKeepOff of its node's point (the
                        // distance a slack lobe keeps off every fitting it does not end at). A far cut end has none
                        OnFar = farCutEnd || farDive ? (Func<V2, bool>)null
                            : far.IsMachine && far.Machine != null ? (q => far.Machine.Contains(q.Floor))
                            : (q => V2.Dist(q, far.Pos) < BoxKeepOff),
                        Bends = (q, t) => { List<V2> n = Native(q); int k = 0; foreach (CordShapeAudit.Bend b in CordShapeAudit.Bends(n, NativeTies(q, t))) if (CordShapeAudit.Why(w, piece.EndA, piece.EndB, n, b) == "unforced") k++; return k; },
                        Kinks = (q, t) => CordShape.Kinks(q).Count,
                        Door = q => w.IsDoor(q.Floor),
                        DoorReturns = q => { CordShape.RingReturns(w, q, out int atDoor); return atDoor; }
                    };
                    V2 o = new V2(nd.Out.X, nd.Out.Z);
                    if (o.Len < 1e-9) continue;
                    V2 oldTip = P[P.Count - 1];
                    string layWhy = null;
                    if (FitTrace) CordLiveEnd.LayWhy = x => layWhy = x;
                    // the far fitting's own straight run from its stub (a box arm, a plug's boot): the lay may lay the whole cord from it
                    List<V2> farRun = null;
                    if (farStub != null && !farCutEnd && !farDive && farStub(s, !atStart) is StubArt.Stub fs && StubRun(P[0], fs) is double fr && fr > 0)
                    {
                        int fn = Math.Max(1, (int)Math.Round(fr / CordLiveEnd.Step));
                        farRun = new List<V2>(fn + 1);
                        for (int k = 0; k <= fn; k++) farRun.Add(P[0] + fs.U * (fr * k / fn));
                    }
                    CordLiveEnd.Result r = CordLiveEnd.Lay(P, nd.Pos, o, site, ties, farLive && !farDive, farOff, farRun: farRun);
                    CordLiveEnd.LayWhy = null;
                    // a tied loop the lay gave up (the cord laid whole from its far plug) takes its band with it
                    if (ties != null && ties.Count > 0 && (r.Ties == null || r.Ties.Count < ties.Count))
                        foreach (CordTie t0 in ties)
                            if (r.Ties == null || !r.Ties.Any(x => V2.Dist(x.At, t0.At) < 1e-6))
                                piece.Decals.RemoveAll(d => d.Kind == DecalKind.CableTie && V2.Dist(d.Pos, t0.At) < 1e-6);
                    s.Pts = Native(r.Pts);
                    s.Ties = r.Ties == null || r.Ties.Count == 0 ? null : NativeTies(r.Pts, r.Ties);
                    if (atStart) s.WhipA = r.Count; else s.WhipB = r.Count;
                    if (r.Kind != CordLiveEnd.Kind.Kept) s.Lay += "+live-" + r.Kind.ToString().ToLowerInvariant() + (layWhy == null ? "" : " (" + layWhy + ")");
                    // a tied loop the lay made wears its band
                    if (r.Kind == CordLiveEnd.Kind.TurnLoop && r.Ties != null && r.Ties.Count > 0)
                    {
                        CordTie t = r.Ties[r.Ties.Count - 1];
                        piece.Decals.Add(new CordDecal(DecalKind.CableTie, t.At, t.Angle, CableTieScale));
                    }
                    // the frayed end rides the tail when there is one, and stays on the tip
                    V2 newTip = r.Pts[r.Pts.Count - 1];
                    V2 newDir = TipDir(s.Pts, atStart);
                    for (int k = 0; k < piece.Decals.Count; k++)
                    {
                        CordDecal d = piece.Decals[k];
                        if (d.Kind != DecalKind.FrayLive || V2.Dist(d.Pos, oldTip) > 0.25) continue;
                        piece.Decals[k] = MakeFray(DecalKind.FrayLive, newTip, newDir, r.Count > 0);
                    }
                    if (atStart) s.LiveLaidA = r; else s.LiveLaidB = r;
                }
            }
        }

        private static PlugSeat SeatOf(List<PlugSeat> seats, V2 tip)
        {
            foreach (PlugSeat st in seats)
            {
                if (st.Lead)
                {
                    if (V2.Dist(tip, st.LeadTip) < 0.08) return st;
                    continue;
                }
                V2 d = tip - st.Boot;
                double al = Dot(d, st.Out), lat = Math.Abs(Dot(d, st.Out.Perp));
                if (lat < 0.03 && al > -0.6 && al < 0.03) return st;
            }
            return null;
        }

        private static V2 SeatBoot(PlugSeat st, V2 tip) => st.Lead ? tip : st.Boot;
        /// <summary>The strip's bar in PowerStrip.png, canvas widths from the centre: middle (X, Z) and half sizes.</summary>
        public const double StripBarX = -0.0234, StripBarZ = -0.0547, StripBarHalfAlong = 0.43, StripBarHalfAcross = 0.086;
        /// <summary>How far off square a junction strip lies, radians: dropped on the floor, not installed.</summary>
        public const double StripSkew = 0.22;
        /// <summary>How far past the strip's free end a cord from behind swings to come round to the sockets.</summary>
        public const double StripWrap = 0.45;
        /// <summary>How far out from its socket a cord coming in from the side has straightened up to arrive square.</summary>
        public const double StripSwing = 0.3;
        /// <summary>How far a plug from behind / off the free end leans from straight out toward the free end, radians.</summary>
        public const double StripLeanBack = 0, StripLeanFree = 0;
        /// <summary>How far a strip plugged into the wall beside it stands back from the wall, cells.</summary>
        public const double StripWallGap = 0.3;

        public struct StripPose
        {
            internal V2 Centre, Along, Side;
            public double Angle;
            /// <summary>The arm the strip's own lead takes; every other arm plugs into a socket.</summary>
            internal Cell LeadArm;
            internal Cell SocketArm, FreeArm, BackArm;
            /// <summary>The socket each arm plugs into, or -1 (no such arm).</summary>
            public int SocketOfSocketArm, SocketOfFreeArm, SocketOfBackArm;

            internal V2 At(double x, double z) => Centre + Along * (x * JunctionStripScale) + Side * (z * JunctionStripScale);
            /// <summary>Which way a plug on the arm's socket stands out of the strip, head on the socket: a cord from the socket side
            /// straight out; one off the free end or from behind leans toward the free end, so it plugs in along its own way and does not
            /// hook round into a plug facing away from it (owner 2026-11-08 12:20 PM, "The modern cable is a bit of a mess").</summary>
            internal V2 PlugOut(Cell arm)
            {
                double t = arm == BackArm ? StripLeanBack : arm == FreeArm ? StripLeanFree : 0;
                return Side * Math.Cos(t) - Along * Math.Sin(t);
            }
            /// <summary>Where a cord from this arm plugged into socket k ends: the plug's own centre, its head on the socket.</summary>
            internal V2 PlugTip(Cell arm, int k) => SocketAt(k) + PlugOut(arm) * PlugTopReach;
            /// <summary>Socket k's centre on the strip's face: a PlugTop is drawn centred here, covering it.</summary>
            internal V2 SocketAt(int k) => At(StripHeads[k], StripHeadZ);
            internal V2 LeadTip => At(StripLeadX, StripLeadZ);

            internal int SocketFor(Cell arm) =>
                arm == SocketArm ? SocketOfSocketArm : arm == FreeArm ? SocketOfFreeArm : arm == BackArm ? SocketOfBackArm : -1;
        }

        private const int StripLeadSeat = -1, StripOverflowSeat = -2;

        /// <summary>Reserve the captive lead and one distinct socket per graph end while sockets last.
        /// Extra ends join under the strip body without a plug.</summary>
        private static int StripSocketFor(CordGraph g, VId v, CordEdge e, bool atA, StripPose sp)
        {
            var ends = IncidentEnds(g, v);
            CordEdge upstream = g.StripLeadOf(v);
            int lead = -1, wanted = -1;
            for (int k = 0; k < ends.Count; k++)
            {
                var q = ends[k];
                if (lead < 0 && upstream != null && ReferenceEquals(q.Edge, upstream)) lead = k;
                if (ReferenceEquals(q.Edge, e) && q.AtA == atA) wanted = k;
            }
            if (wanted < 0) throw new KeyNotFoundException("Cord end is absent from its graph's incident index.");
            if (lead < 0)
                for (int k = 0; k < ends.Count; k++)
                {
                    V2 d = ArmDir(g, ends[k].Edge, ends[k].AtA);
                    if (new Cell((int)d.X, (int)d.Z) == sp.LeadArm) { lead = k; break; }
                }
            if (wanted == lead) return StripLeadSeat;
            // Reserve the preferred sockets first. The ends still waiting take the free
            // sockets in incident order, so count how many such ends precede this one.
            int used = 0, waitingBefore = wanted - (lead >= 0 && lead < wanted ? 1 : 0);
            for (int k = 0; k < ends.Count; k++)
            {
                if (k == lead) continue;
                var q = ends[k];
                V2 d = ArmDir(g, q.Edge, q.AtA);
                int socket = sp.SocketFor(new Cell((int)d.X, (int)d.Z));
                if (socket < 0 || (used & (1 << socket)) != 0) continue;
                used |= 1 << socket;
                if (k == wanted) return socket;
                if (k < wanted) waitingBefore--;
            }
            for (int socket = 0; socket < StripHeads.Length; socket++)
            {
                if ((used & (1 << socket)) != 0) continue;
                if (waitingBefore == 0) return socket;
                waitingBefore--;
            }
            return StripOverflowSeat;
        }

        private static Cell Turn(Cell d) => new Cell(-d.Z, d.X);                         // +90 degrees
        private static V2 AsV2(Cell d) => new V2(d.X, d.Z);

        /// <summary>How a Modern junction's strip lies. The art is fixed: looking at the sockets, the lead leaves to the right. So
        /// the sockets face the T's stem (a 4-way picks a side from the seed), the lead takes the arm to their right, the arm to
        /// their left comes in over the free end, and a 4-way's back arm swings round that end, inside it, so the two never cross.
        /// A pure function of the graph and the seed, so the strip and the cords that plug into it agree.</summary>
        public static StripPose PoseStrip(CordGraph g, VId v, ulong seed)
        {
            CordNode nd = g.Nodes[v];
            CordRng r = CordRng.Of(seed, "jstrip", nd.Cell.X, nd.Cell.Z);
            HashSet<Cell> arms = g.ArmsOf(v);
            var order = new[] { new Cell(0, 1), new Cell(1, 0), new Cell(0, -1), new Cell(-1, 0) };
            // the sockets' side: opposite the arm a T lacks; a 4-way (or a blob with every side taken) any side; never empty-handed
            List<Cell> missing = order.Where(c => !arms.Contains(c)).ToList();
            Cell faces = missing.Count > 0 ? new Cell(-missing[0].X, -missing[0].Z) : order[r.Int(0, 3)];
            if (missing.Count > 1)
            {
                // fewer than three arms: keep the sockets on a side a cord really arrives from, and the lead on its own arm
                foreach (Cell c in order) if (arms.Contains(c) && arms.Contains(new Cell(c.Z, -c.X))) { faces = c; break; }
            }
            // the captive lead supplies the strip: aim it along the upstream graph edge, never a device branch
            CordEdge upstream = g.StripLeadOf(v);
            if (upstream != null)
            {
                V2 d = ArmDir(g, upstream, upstream.A == v);
                faces = new Cell(-(int)d.Z, (int)d.X);
            }
            Cell lead = new Cell(faces.Z, -faces.X);                                         // -90 degrees from the sockets
            // With an upstream edge, clearance follows that actual lead connection.
            // The geometric arm rule is only a fallback when no upstream edge exists.
            bool toWall;
            if (upstream != null)
            {
                bool atA = upstream.A == v;
                CordNode far = g.Nodes[atA ? upstream.B : upstream.A];
                toWall = (far.Type == NodeType.StubWall || far.Type == NodeType.StubRock)
                    && V2.Dist(nd.Pos, atA ? upstream.PB : upstream.PA) <= CordGraph.BesideWall;
            }
            else toWall = g.WallArmsOf(v).Contains(lead);
            Cell free = new Cell(-lead.X, -lead.Z), back = new Cell(-faces.X, -faces.Z);
            bool hasBack = arms.Contains(back), hasFree = arms.Contains(free), hasFace = arms.Contains(faces);
            double skew = r.Range(-StripSkew, StripSkew);
            // a strip whose lead goes into the power switch beside it lies square, its lead on the switch stub's axis (OnSwitchAxis)
            MachineInfo sw = upstream != null ? SwitchBeside(g, upstream, v, nd, lead) : null;
            if (sw != null) skew = 0;
            V2 along = CordAudit.Rot(AsV2(lead), skew), side = CordAudit.Rot(AsV2(faces), skew);
            // the plugs stand out on the sockets' side: the strip sits back a little, so strip and plugs centre on the node
            // one plugged into the wall stands back from it a little, so its lead is a short cord and not its nub pressed on the outlet
            V2 centre = nd.Pos - side * 0.06 - along * (toWall ? StripWallGap : 0);
            if (toWall && upstream != null)
            {
                CordNode far = g.Nodes[upstream.A == v ? upstream.B : upstream.A];
                if (far.Type == NodeType.StubWall) centre = OnWallLeadArc(centre, along, side, far);
            }
            if (sw != null) centre = OnSwitchAxis(centre, along, side, sw);
            return new StripPose
            {
                Centre = centre,
                Along = along, Side = side, Angle = Math.Atan2(along.Z, along.X),
                LeadArm = lead, SocketArm = faces, FreeArm = free, BackArm = back,
                SocketOfBackArm = hasBack ? 0 : -1,
                SocketOfFreeArm = hasFree ? (hasBack ? 1 : 0) : -1,
                SocketOfSocketArm = hasFace ? 2 : -1,
            };
        }

        /// <summary>The power switch (a side-port machine) in the cell the strip's lead arm points at, when the strip's lead edge goes to it; else null.</summary>
        private static MachineInfo SwitchBeside(CordGraph g, CordEdge upstream, VId v, CordNode nd, Cell lead)
        {
            CordNode far = g.Nodes[upstream.A == v ? upstream.B : upstream.A];
            MachineInfo m = far.IsMachine ? far.Machine : null;
            if (m == null || !m.SidePorts) return null;
            return m.Contains(new Cell(nd.Cell.X + lead.X, nd.Cell.Z + lead.Z)) ? m : null;
        }

        /// <summary>RIMMANDRAKE_STRAIGHTEN_SLACK_SWITCH_CORD_EXIT_HIS_STATION_THREE (the owner, ArchBig, 2026-12-04, walk station 3: "cord angle emerges misaligned
        /// with a cord stump in the art"). A strip beside a power switch feeds it by its nub, straight along the strip (StripNub): a skewed strip, or one set back
        /// across its axis, sent the cord into the switch's stub up to StripSkew off the stub's line (5.9 degrees at station 3), and a cord shorter than a quarter
        /// cell cannot turn back onto the stub without a kink. So the strip lies square (skew 0) and slides sideways, at most <see cref="StripArcSlide"/>, until its
        /// lead tip lies on the switch stub's axis: the strip's lead, the nub and the stub are one line.</summary>
        private static V2 OnSwitchAxis(V2 centre, V2 along, V2 side, MachineInfo sw)
        {
            V2 c = new V2(sw.X0 + 0.5, sw.Z0 + 0.5);
            V2 tip = centre + along * (StripLeadX * JunctionStripScale) + side * (StripLeadZ * JunctionStripScale);
            double off = Dot(tip - c, side);
            return centre - side * Math.Max(-StripArcSlide, Math.Min(StripArcSlide, off));
        }

        /// <summary>How far (cells) a strip plugged into the wall beside it may slide sideways to put its lead on one arc.</summary>
        public const double StripArcSlide = 0.3;

        /// <summary>Owner 2026-11-09 ("Yes all": the tight S on the short wall-plug-to-strip lead): the lead leaves the wall plug's boot along
        /// the plug's axis and enters the strip's end cap along the strip, and both slopes must hold; with the two ends offset sideways that
        /// short cord can only be an S. Slid sideways (up to <see cref="StripArcSlide"/>) so the chord from the wall plug's boot end to the
        /// lead tip bisects the two directions, the eased lead is one smooth arc (a straight line when the strip lies square).</summary>
        private static V2 OnWallLeadArc(V2 centre, V2 along, V2 side, CordNode wall)
        {
            V2 into = wall.Into;
            double back = WallMount.FaceOf(into) == WallFaceKind.South ? 0 : (CordAudit.PlugFaceU + ExtPlugBootU) * WallPlugScale - WallPlugSeat(into);
            V2 boot = wall.Face - into * back;
            V2 bis = (into * -1 - along).Norm();
            V2 tip = centre + along * (StripLeadX * JunctionStripScale) + side * (StripLeadZ * JunctionStripScale);
            double den = side.X * bis.Z - side.Z * bis.X;
            if (Math.Abs(den) < 0.2) return centre;
            V2 off = tip - boot;
            double c = -(off.X * bis.Z - off.Z * bis.X) / den;
            if (Dot(off, bis) <= 0) return centre;
            return centre + side * Math.Max(-StripArcSlide, Math.Min(StripArcSlide, c));
        }

        /// <summary>The cardinal direction from a point just outside a machine's footprint into it.</summary>
        internal static V2 IntoMachine(MachineInfo m, V2 p)
        {
            double l = m.X0 - p.X, rgt = p.X - (m.X0 + m.W), b = m.Z0 - p.Z, t = p.Z - (m.Z0 + m.H);
            double best = Math.Max(Math.Max(l, rgt), Math.Max(b, t));
            if (best == l) return new V2(1, 0);
            if (best == rgt) return new V2(-1, 0);
            if (best == b) return new V2(0, 1);
            return new V2(0, -1);
        }

        /// <summary>The lateral spread axis for parallel strands, the same whichever way the cord runs,
        /// so a strand keeps its side from one end of a short cord to the other.</summary>
        private static V2 Side(V2 a) => new V2(Math.Abs(a.Z), Math.Abs(a.X)).Norm();

        /// <summary>Reshape one end of a laid strand so it arrives where and how the end's art expects:
        /// into a junction arm's tip along the arm, onto the plug point heading into the machine, onto
        /// a stub face heading into it, or straight out of a conduit end.</summary>
        /// <summary>How an end's fitting takes the cord: the point it plugs in at (<paramref name="target"/>), the way it goes in there, the straight bit before it, how roomy the old
        /// approach may be, and for a strip socket whether the cord must first swing round the strip (1 from behind, 2 past its free end). False for an end with no fitting.</summary>
        private static bool EndPose(CordWorld w, CordGraph g, CordEdge e, bool atA, List<V2> P, int i, int n, BuildOptions opt, out V2 target, out V2 arrive, out double straight, out double roomy, out int swing)
        {
            VId v = atA ? e.A : e.B;
            CordNode nd = g.Nodes[v];
            double lat = n == 1 ? 0 : (i - (n - 1) / 2.0);
            target = arrive = default(V2);
            straight = 0.15; roomy = 0; swing = 0;
            if (nd.Type == NodeType.Junction && opt.PileFor(nd.Cell) == PileArt.Strips)
            {
                StripPose sp = PoseStrip(g, v, opt.Seed);
                V2 ad = ArmDir(g, e, atA);
                var arm = new Cell((int)ad.X, (int)ad.Z);
                int socket = StripSocketFor(g, v, e, atA, sp);
                if (socket == StripLeadSeat)
                {
                    // the strip's own lead: into the nub at its end, no plug
                    target = sp.LeadTip + sp.Side * (lat * 0.015);
                    arrive = -sp.Along;
                    straight = 0.1;
                }
                else if (socket == StripOverflowSeat)
                {
                    target = sp.At(StripBarX, StripBarZ);
                    arrive = -ad;
                }
                else
                {
                    // a bundle shares one plug, as a device lead does: its strands close up to the socket
                    bool rightAngle = StripSocketPose(g, e, atA, opt, sp, arm, socket, out target, out V2 boot);
                    arrive = -boot;
                    straight = 0.22;
                    roomy = 1.2;
                    swing = !rightAngle && arm == sp.BackArm ? 1 : 0;
                }
            }
            else if (nd.Type == NodeType.Junction)
            {
                V2 a = ArmDir(g, e, atA);
                // the bigger round-5 box: tuck out along the arm, but never past the far node (or the middle, when the far node is a junction that tucks too); never shorter than before
                CordNode far = g.Nodes[atA ? e.B : e.A];
                double fd = V2.Dist(nd.Pos, far.Pos), limit = far.Type == NodeType.Junction && !far.IsBlob ? 0.46 * fd : fd - 0.05;
                double tuck = Math.Min(ArmTuck * JunctionScale, Math.Max(ArmTuck, limit));
                target = nd.Pos + a * tuck + Side(a) * (lat * 0.03);
                arrive = -a;
            }
            else if (nd.IsMachine && nd.Machine != null)
            {
                target = atA ? e.PA : e.PB;
                // a standing lamp takes its cord on the side the cord comes from: its plug point is the top of its cell, so a cord laid in from below
                // or beside ran past the lamp and hooked back over it (blind judge p15a, every look: "the lamp lead overshoots and hairpins back"). The run
                // under the lamp's art to its centre hides which side it went in by
                bool baseLamp = CordGraph.BaseLampApproach(nd.Machine);
                if (baseLamp)
                    target = LampEntryOnFloor(w, nd.Machine, BackAlong(P, !atA, LampLook));
                else if (nd.Machine.Kind == MachineKind.Lamp && nd.Machine.W == 1 && nd.Machine.H == 1)
                    target = LampEntry(nd.Machine, BackAlong(P, !atA, LampLook));
                arrive = IntoMachine(nd.Machine, target);
                if (g.Slides(nd.Machine) || baseLamp) arrive = CordGraph.SlideArrive(nd.Machine, target, arrive);
                // a pole or mast right against the tip of the box arm its lead leaves by, the box beside or above it: the lead comes
                // down to the foot from the arm's side (one quarter turn), where it came round to rise into the foot from below. Half a
                // cell from the arm there is no room to come round: the lead left the arm 31 degrees off (the owner's review map under
                // two looks). It still ends under the foot (owner's sitting 2026-11-08); a box below the pole keeps the rise.
                if (nd.Machine.Foot && !nd.Machine.HasHome)
                {
                    CordNode fbox = g.Nodes[atA ? e.B : e.A];
                    if (fbox.Type == NodeType.Junction && !fbox.IsBlob && opt.PileFor(fbox.Cell) != PileArt.Strips)
                    {
                        V2 farm = ArmDir(g, e, !atA);
                        V2 ftip = fbox.Pos + farm * (StubArt.BoxArm * JunctionScale);
                        if (farm.Z < 0.5 && nd.Machine.Contains((ftip + farm * 0.05).Floor))
                        {
                            target = new V2(nd.Machine.X0 + nd.Machine.W / 2.0, nd.Machine.Z0 + FootTuck) + Side(new V2(0, 1)) * (lat * 0.03);
                            arrive = new V2(0, -1);
                            straight = 0.05;
                        }
                    }
                }
                // a machine (a standing lamp too) against the tip of the box arm its lead leaves by takes the lead straight in on the arm's
                // line, just inside its edge; IntoArt carries it on under the art
                if (ArmInto(g, e, atA, opt) is V2 armIn)
                {
                    CordNode box = g.Nodes[atA ? e.B : e.A];
                    target = box.Pos + armIn * (StubArt.BoxArm * JunctionScale + 0.06) + Side(armIn) * (lat * 0.03);
                    arrive = armIn;
                    baseLamp = false;
                }
                if (baseLamp) straight = Math.Max(straight, 0.3);
                // a power switch's stub: in on the stub's line, the cord's last bit straight along it past the stub's tip (owner 2026-11-16)
                if (nd.Machine.SidePorts) straight = Math.Max(straight, 0.3);
            }
            // RIMMANDRAKE_BIND_SLACK_STUB_ANGLE_RULE_FOURTH_ASK (owner 2026-11-16, station 12): a run that ends inside a wall or rock enters its face
            // exactly as a run through it does ("simply not show sparking ends that are inside walls"; "Rock and wall should act the same")
            else if (nd.IsStub && nd.Into.Len > 0.5)
            {
                // a junction in the same cell (the run ends one cell into the wall right at a T): line
                // the stub up with the junction's arm, which starts on the junction's own (jittered) point
                CordNode other = g.Nodes[atA ? e.B : e.A];
                V2 basePos = nd.Pos;
                if (other.Type == NodeType.Junction && other.Cell == nd.Cell)
                {
                    V2 d = nd.Pos - other.Pos;
                    basePos = other.Pos + nd.Into * (d.X * nd.Into.X + d.Z * nd.Into.Z);
                    // with no fitting of its own on the face (a machine, water: a wall has its plate) the junction's arm is the fitting, and
                    // the cord runs on out of the arm's tip under what it goes into, the slope rule's chord and a sample past the face
                    if (nd.Type != NodeType.StubWall && nd.Type != NodeType.StubRock) basePos = nd.Face + nd.Into * StubDip;
                    // the junction is a power strip whose plug points at this face (StripSocketPose): the cord enters the face on that plug's line
                    if (opt.PileFor(other.Cell) == PileArt.Strips)
                    {
                        VId ov = atA ? e.B : e.A;
                        StripPose osp = PoseStrip(g, ov, opt.Seed);
                        int osock = StripSocketFor(g, ov, e, !atA, osp);
                        V2 oad = ArmDir(g, e, !atA);
                        if (osock >= 0 && StripSocketPose(g, e, !atA, opt, osp, new Cell((int)oad.X, (int)oad.Z), osock, out V2 otip, out V2 oout) && Dot(oout, nd.Into) > 0.99)
                            basePos = otip + nd.Into * Dot(basePos - otip, nd.Into);
                    }
                }
                // two stubs in one cell (a conduit cell between a machine and water): the machine's end wears no box (AtOwnJunction) and runs
                // on under the machine the same way
                else if (nd.Type == NodeType.StubDevice && other.IsStub && other.Cell == nd.Cell) basePos = nd.Face + nd.Into * StubDip;
                target = basePos + Side(nd.Into) * (lat * 0.03);
                arrive = nd.Into;
                // the device stub's little box (Junctions look) sits DeviceBoxBack off the face: the cord runs straight past its arm's tip
                // before it bends, so it leaves the arm on the arm's line (owner 2026-11-09 slope rule, 2026-11-16 junction box stubs)
                if (nd.Type == NodeType.StubDevice && AtOwnJunction(g, e, nd)) { }
                // the device box's arm points the way the conduit comes: where the run turns the corner into the machine in the stub's own
                // cell, the cord goes into the box from the side (it had to turn a quarter in half a cell to meet an arm that always
                // pointed straight out from the machine, against a wall there it could not: random world 94)
                else if (nd.Type == NodeType.StubDevice && DeviceWearsBox(g, e, nd, opt) && DeviceArm(g, e, atA, nd) is V2 da && Dot(da, nd.Into) > -0.5)
                {
                    target = nd.Face - nd.Into * DeviceBoxBack + Side(da) * (lat * 0.03);
                    arrive = -da;
                    straight = DeviceBoxArm + 0.15;
                }
                else if (nd.Type == NodeType.StubDevice && DeviceWearsBox(g, e, nd, opt))
                    straight = DeviceBoxBack + DeviceBoxArm + 0.15;
                // the device stub's strip (Modern) lies along the cord, its lead toward it: the cord ends in the lead's tip, along it
                // (it lay across the cord with its lead pointing aside, a bare lead: RIMMANDRAKE_FINISH_SLACK_TONIGHT_TWO_DECIDERS_RED_AT_CERTIFICATE)
                else if (nd.Type == NodeType.StubDevice)
                {
                    // (its lead points the way the conduit comes, as the device box's arm does: DeviceArm)
                    V2 lead = DeviceArm(g, e, atA, nd);
                    target = DeviceStripLeadTip(nd.Face, nd.Into, lead);
                    arrive = -lead;
                    straight = 0.2;
                }
            }
            else if (nd.Type == NodeType.Tangle && nd.Cells != null)
            {
                // Junction piles retain nearest-port entry. Strip piles allocate distinct sockets
                // to graph ends, then reserve those sockets against internal heap cables.
                List<PilePort> ports = PortsOf(PileConnectors(w, nd, opt, true, IncidentEnds(g, v).Count));
                if (ports.Count == 0) return false;
                PilePort q = opt.PileFor(nd.Cell) == PileArt.Strips
                    ? ports[PileSockets(g, v, ports)[(e, atA)]]
                    : EntryPort(ports, atA ? e.PA : e.PB);
                target = q.Tip + Side(q.Out) * (lat * 0.02);
                arrive = -q.Out;
                straight = 0.22;
            }
            else if (nd.Type == NodeType.Terminal && !nd.Seam)
            {
                V2 o = new V2(nd.Out.X, nd.Out.Z).Norm();
                target = nd.Pos + Side(o) * (lat * 0.03);
                arrive = o;
                straight = 0.6;
            }
            else return false;
            return true;
        }

        private static List<V2> AttachEnd(CordWorld w, CordGraph g, CordEdge e, bool atA, List<V2> P, int i, int n, BuildOptions opt)
        {
            VId v = atA ? e.A : e.B;
            CordNode nd = g.Nodes[v];
            if (!EndPose(w, g, e, atA, P, i, n, opt, out V2 target, out V2 arrive, out double straight, out double roomy, out int swing)) return P;
            if (swing != 0)
            {
                StripPose sp = PoseStrip(g, v, opt.Seed);
                V2 ad = ArmDir(g, e, atA);
                V2 onSide = target + sp.PlugOut(new Cell((int)ad.X, (int)ad.Z)) * StripSwing;
                // from behind: first out past the free end, so the cord comes round the strip instead of under it, into a plug leaning its way
                P = SwingIn(w, P, !atA, sp.Centre, sp.At(StripHeads[0], 0) - sp.Along * StripWrap - sp.Side * 0.2, onSide);
            }
            // a cut end keeps the old approach: its live end runs straight out of the conduit end and its dead end curls limp (break_live_and_dead_ends_differ).
            // Only the cut end: the fitting at a cut lead's other end comes round like any other, keeping 1.2 cells clear of the cut end's run (keepFar)
            // (blind cycle 1: that end took the old approach too and hooked out of its junction arm, 53 of 82 unforced bends over 80 random scenes)
            if (opt.Lay.FairBends && !(nd.Type == NodeType.Terminal && !nd.Seam))
            {
                Func<V2, bool> clear = ArriveClear(w, P, target, nd.IsMachine ? nd.Machine : null);
                CordNode farNd = g.Nodes[atA ? e.B : e.A];
                double keepFar = farNd.Type == NodeType.Terminal && !farNd.Seam ? 1.2 : 0.5;
                List<V2> round = CordShape.ArriveRound(P, !atA, target, arrive, straight, clear, out double turned, keepFar);
                // a one-cell machine takes its plug on whichever side the cord comes round to with the least turn (the side that faces vanilla's hookup cell
                // made a cord laid in from beside or below run past a standing lamp and hook back over its top: blind judge p15a, every look)
                MachineInfo m = nd.IsMachine ? nd.Machine : null;
                if (m != null && m.W == 1 && m.H == 1 && !m.HasHome && !m.Foot && !m.SidePorts && !CordEntry.AtCorners(m.DefName))
                    foreach (Cell side in new[] { new Cell(m.X0, m.Z0 + 1), new Cell(m.X0 + 1, m.Z0), new Cell(m.X0, m.Z0 - 1), new Cell(m.X0 - 1, m.Z0) })
                    {
                        V2 t2 = m.Kind == MachineKind.Lamp ? LampEntry(m, side.Centre) : CordGraph.PlugPoint(m, side, g.Slides(m));
                        if (V2.Dist(t2, target) < 0.05 || !w.IsWalkable(t2.Floor)) continue;
                        V2 a2 = IntoMachine(m, t2);
                        if (g.Slides(m) || CordGraph.BaseLampApproach(m)) a2 = CordGraph.SlideArrive(m, t2, a2);
                        double s2 = CordGraph.BaseLampApproach(m)
                            ? Math.Max(straight, 0.3) : straight;
                        List<V2> r2 = CordShape.ArriveRound(P, !atA, t2, a2, s2, ArriveClear(w, P, t2, m), out double turned2, keepFar);
                        if (r2 != null && turned2 < turned - SideSwitchGain) { round = r2; turned = turned2; }
                    }
                if (round != null) return round;
            }
            return CordLayer.Approach(w, P, !atA, target, arrive, straight, roomy);
        }

        /// <summary>Replace a faulty base approach after fairing and plug exits.
        /// Fit from an unchanged incoming segment to a short exterior straight,
        /// then continue along that same line under the foot. Preserve the far
        /// fitting and every tie; accept only a clear turn with clean joins.</summary>
        private static List<V2> RoundLampArrival(CordWorld w, CordGraph g, CordEdge e,
                                                 List<V2> P, List<CordTie> ties, bool atStart)
        {
            CordNode nd = g.Nodes[atStart ? e.A : e.B];
            MachineInfo m = nd.IsMachine ? nd.Machine : null;
            if (!CordGraph.BaseLampApproach(m) || P.Count < 4) return P;
            V2 c = ArtTarget(m);
            if (!m.Contains(c.Floor)) return P;
            double oldLength = Geo.Length(P);
            if (CordShape.CurvatureFaults(P, ties,
                from: atStart ? 0 : Math.Max(0, oldLength - 3.5),
                to: atStart ? 3.5 : double.MaxValue).Count == 0) return P;

            var Q = new List<V2>(P);
            if (atStart) Q.Reverse();
            if (V2.Dist(Q[Q.Count - 1], c) > 0.01) return P;
            double[] cum = Geo.CumLen(Q);
            double keepFar = 0.35;
            List<CordTie> orientedTies = ties;
            if (atStart && ties != null)
            {
                orientedTies = new List<CordTie>(ties.Count);
                foreach (CordTie original in ties)
                {
                    CordTie t = original;
                    t.S0 = oldLength - original.S1;
                    t.S1 = oldLength - original.S0;
                    orientedTies.Add(t);
                }
            }
            if (orientedTies != null)
                foreach (CordTie t in orientedTies)
                    keepFar = Math.Max(keepFar, t.S1 + 0.1);
            double maxBack = Math.Min(3.5, oldLength - keepFar);
            if (maxBack < 0.4) return P;

            List<V2> boxes = OtherBoxes(g, e);
            Func<V2, bool> ground = ArriveClear(w, Q, c, m);
            bool Inside(V2 q) => q.X >= m.X0 && q.X <= m.X0 + m.W
                && q.Z >= m.Z0 && q.Z <= m.Z0 + m.H;
            bool CommonClear(V2 q)
            {
                if (!w.IsWalkable(q.Floor)) return false;
                foreach (MachineInfo other in w.Machines)
                    if (UnderLampArt(other, q.Floor)) return false;
                foreach (V2 box in boxes)
                    if (V2.Dist(q, box) < BoxKeepOff) return false;
                return true;
            }
            bool BodyClear(V2 q) => CommonClear(q) && ground(q);
            bool Clearance(V2 q, double margin) =>
                Inside(q) || w.Clearance(q) >= LayParams.RC + margin;

            foreach (double radius in new[] { 0.78, 0.62, 0.5, 0.4, 0.3, 0.24, 0.18, 0.14, 0.125 })
            {
                List<V2> best = null;
                double bestCost = double.MaxValue;
                int lastJoin = -1;
                for (double back = 0.4; back <= maxBack + 1e-9; back += 0.1)
                {
                    int j = Array.BinarySearch(cum, oldLength - back);
                    if (j < 0) j = ~j;
                    j = Math.Max(1, Math.Min(j, Q.Count - 2));
                    if (j == lastJoin || cum[j] < keepFar || !BodyClear(Q[j])) continue;
                    lastJoin = j;
                    V2 incoming = Q[j] - Q[j - 1];
                    if (incoming.Len < 1e-9) continue;
                    double heading = Math.Atan2(incoming.Z, incoming.X);
                    V2 preferred = ArtEntry(m, Q[j], 0.02);
                    V2[] entries =
                    {
                        preferred,
                        new V2(m.X0 + m.W + 0.02, c.Z),
                        new V2(m.X0 - 0.02, c.Z)
                    };
                    for (int ei = 0; ei < entries.Length; ei++)
                    {
                        V2 entry = entries[ei];
                        bool duplicate = false;
                        for (int k = 0; k < ei; k++)
                            if (V2.Dist(entry, entries[k]) < 1e-8) duplicate = true;
                        if (duplicate || !BodyClear(entry)) continue;
                        V2 arrive = (c - entry).Norm();
                        if (arrive.Len < 0.5) continue;
                        double arrivalHeading = Math.Atan2(arrive.Z, arrive.X);
                        V2 axis = entry - c;
                        double tailLength = axis.Len;
                        bool Clear(V2 q)
                        {
                            if (!CommonClear(q)) return false;
                            if (!Inside(q)) return ground(q);
                            V2 offset = q - c;
                            double along = (offset.X * axis.X + offset.Z * axis.Z) / tailLength;
                            double across = Math.Abs(offset.X * axis.Z - offset.Z * axis.X) / tailLength;
                            return across <= 1e-8 && along >= -1e-8
                                && along <= tailLength + 1e-8 && q.Z <= c.Z + 1e-8;
                        }
                        foreach (double straight in new[] { 0.0, 0.06, 0.18, 0.3 })
                        {
                            V2 end = entry - arrive * straight;
                            if (!BodyClear(end)) continue;
                            foreach (CordShape.Dubins.Path dp in
                                CordShape.Dubins.All(Q[j], heading, end, arrivalHeading, radius))
                            {
                                double newTail = dp.Len + straight + tailLength;
                                double cost = dp.Turning
                                    + 0.15 * Math.Abs(newTail - (oldLength - cum[j]))
                                    + 0.005 * back;
                                if (cost >= bestCost || dp.Turning > Math.PI
                                    || newTail > oldLength - cum[j] + 0.8) continue;
                                List<V2> arc = CordShape.Dubins.Sample(Q[j], heading, dp, 0.0125);
                                if (arc.Count == 0 || V2.Dist(arc[arc.Count - 1], end) > 1e-6) continue;
                                arc[arc.Count - 1] = end;
                                var R = Q.GetRange(0, j + 1);
                                void Add(V2 q)
                                {
                                    if (V2.Dist(R[R.Count - 1], q) > 1e-8) R.Add(q);
                                }
                                void Line(V2 to)
                                {
                                    V2 from = R[R.Count - 1];
                                    int steps = Math.Max(1, (int)Math.Ceiling(V2.Dist(from, to) / 0.0125));
                                    for (int k = 1; k <= steps; k++)
                                        Add(from + (to - from) * (k / (double)steps));
                                }
                                foreach (V2 q in arc) Add(q);
                                Line(entry);
                                Line(c);
                                bool clear = true;
                                for (int k = j; k + 1 < R.Count && clear; k++)
                                    clear = CordShape.RepairSegmentClear(null, R[k], R[k + 1], Clear, Clearance);
                                if (!clear
                                    || CrossingsOf(R, j, R.Count - 1) > CrossingsOf(Q, j, Q.Count - 1)
                                    || CordShape.CurvatureFaults(R, orientedTies,
                                        from: Math.Max(CordShape.RepairPin, cum[j] - 0.65),
                                        radiusTarget: 0.12).Count != 0) continue;
                                best = R;
                                bestCost = cost;
                            }
                        }
                    }
                }
                if (best == null) continue;
                if (atStart)
                {
                    double delta = Geo.Length(best) - oldLength;
                    if (ties != null)
                        for (int k = 0; k < ties.Count; k++)
                        {
                            CordTie t = ties[k];
                            t.S0 += delta;
                            t.S1 += delta;
                            ties[k] = t;
                        }
                    best.Reverse();
                }
                return best;
            }
            return P;
        }

        /// <summary>A one-cell machine moves its plug to another side only for this much less turn (radians): where the hookup's own side comes round well, it stays.</summary>
        private const double SideSwitchGain = 0.35;

        /// <summary>Where a cord coming round to its fitting may lie: walkable ground clear of walls, not in under furniture, another machine or a door it did not already go through.
        /// The last 0.3 cell before the fitting is the fitting's own ground (a wall plate sits at the face, a plug just off the art).</summary>
        private static Func<V2, bool> ArriveClear(CordWorld w, List<V2> P, V2 target, MachineInfo own)
        {
            var doors = new HashSet<Cell>();
            foreach (V2 q in P) if (w.IsDoor(q.Floor)) doors.Add(q.Floor);
            // the other machines' cells within reach of this end (an end comes round inside three cells of its fitting)
            var machine = new HashSet<Cell>();
            foreach (MachineInfo m in w.Machines)
            {
                // by footprint, not reference: a graph reduced from an earlier copy of the world holds that copy's machine infos (the sliced lay laid a lamp's cord round its own cell)
                if ((own != null && m.X0 == own.X0 && m.Z0 == own.Z0 && m.W == own.W && m.H == own.H) || m.X0 > target.X + 4 || m.X0 + m.W < target.X - 4 || m.Z0 > target.Z + 4 || m.Z0 + m.H < target.Z - 4) continue;
                for (int x = m.X0; x < m.X0 + m.W; x++)
                    for (int z = m.Z0; z < m.Z0 + m.H; z++) machine.Add(new Cell(x, z));
            }
            return q =>
            {
                Cell c = q.Floor;
                // The routed body must stay outside a base lamp. IntoArt alone
                // adds its straight, low run inside the closed footprint.
                if (CordGraph.BaseLampApproach(own)
                    && q.X >= own.X0 && q.X <= own.X0 + own.W
                    && q.Z >= own.Z0 && q.Z <= own.Z0 + own.H) return false;
                if (!w.IsWalkable(c)) return own != null && own.Contains(c) && V2.Dist(q, target) < 0.3;
                if (V2.Dist(q, target) < 0.3) return true;
                if (w.IsFurniture(c) || (w.IsDoor(c) && !doors.Contains(c)) || machine.Contains(c)) return false;
                return w.Clearance(q) >= LayParams.RC;
            };
        }

        /// <summary>Bend a cord that does not arrive from the sockets' side out through the given points, so it comes round to its
        /// socket in a loose curve instead of a hairpin under the plug. Unchanged if that ground is not open.</summary>
        private static List<V2> SwingIn(CordWorld w, List<V2> P, bool atEnd, V2 centre, params V2[] via)
        {
            if (P.Count < 4 || via.Any(q => !w.IsWalkable(q.Floor))) return P;
            var Q = new List<V2>(P);
            if (!atEnd) Q.Reverse();
            int j = Q.Count - 1;
            while (j > 1 && V2.Dist(Q[j], centre) < 0.85) j--;
            if (j < 1) return P;
            var stops = new List<V2> { Q[j - 1], Q[j] };
            stops.AddRange(via);
            List<V2> bend = Geo.Resample(Geo.Catmull(stops, 10), 0.05);
            if (bend.Any(q => !w.IsWalkable(q.Floor))) return P;
            var round = new List<V2>(Q.GetRange(0, j + 1));
            int from = bend.FindIndex(q => V2.Dist(q, Q[j]) < 0.03);
            round.AddRange(from < 0 ? bend : bend.GetRange(from + 1, bend.Count - from - 1));
            if (!atEnd) round.Reverse();
            return round;
        }


        /// <summary>How far back along a cord (cells) <see cref="LampEntry"/> looks to see which side of a lamp it comes from.</summary>
        public const double LampLook = 1.1;

        /// <summary>Base lamps enter below the foot or horizontally at base height.
        /// Zero-offset lamps retain their existing entry geometry.</summary>
        internal static V2 LampEntry(MachineInfo m, V2 from)
        {
            if (!CordGraph.BaseLampApproach(m))
            {
                double cx = m.X0 + 0.5, cz = m.Z0 + 0.5, dx = from.X - cx, dz = from.Z - cz;
                if (dz >= Math.Abs(dx) * 0.6) return new V2(cx, m.Z0 + 1.02);
                if (Math.Abs(dx) >= Math.Abs(dz)) return new V2(dx > 0 ? m.X0 + 1.08 : m.X0 - 0.08, cz - 0.1);
                return new V2(cx, m.Z0 - 0.08);
            }
            return ArtEntry(m, from, 0.08);
        }

        // LampEntry has no world. Its callers choose an open exterior side;
        // a nearly centred approach from above prefers east, then west.
        internal static V2 LampEntryOnFloor(CordWorld w, MachineInfo m, V2 from)
        {
            V2 preferred = LampEntry(m, from);
            if (!CordGraph.BaseLampApproach(m) || w.IsWalkable(preferred.Floor)) return preferred;
            V2 c = ArtTarget(m);
            bool westFirst = preferred.X < m.X0
                || (preferred.Z < m.Z0 && from.X < c.X - 0.15);
            foreach (int sign in westFirst ? new[] { -1, 1 } : new[] { 1, -1 })
            {
                V2 entry = new V2(sign > 0 ? m.X0 + m.W + 0.08 : m.X0 - 0.08, c.Z);
                if (w.IsWalkable(entry.Floor)) return entry;
            }
            return preferred;
        }

        private static V2 ArtEntry(MachineInfo m, V2 from, double pad)
        {
            V2 c = ArtTarget(m), d = from - c;
            if (CordGraph.BaseLampApproach(m))
            {
                // A ray that reaches the bottom keeps its radial tail.
                // Other approaches enter horizontally at base height.
                if (d.Z < 0
                    && Math.Abs(d.X) * (c.Z - m.Z0) <= -d.Z * (m.W / 2.0))
                {
                    V2 edge = c + d * ((m.Z0 - c.Z) / d.Z);
                    return edge + d.Norm() * pad;
                }
                bool east = Math.Abs(d.X) < 0.15 || d.X > 0;
                return new V2(east ? m.X0 + m.W + pad : m.X0 - pad, c.Z);
            }
            d = d.Len > 1e-9 ? d.Norm() : new V2(0, -1);
            double t = double.MaxValue;
            if (d.X > 1e-9) t = Math.Min(t, (m.X0 + m.W - c.X) / d.X);
            else if (d.X < -1e-9) t = Math.Min(t, (m.X0 - c.X) / d.X);
            if (d.Z > 1e-9) t = Math.Min(t, (m.Z0 + m.H - c.Z) / d.Z);
            else if (d.Z < -1e-9) t = Math.Min(t, (m.Z0 - c.Z) / d.Z);
            return c + d * (Math.Max(0, t) + pad);
        }

        /// <summary>The point <paramref name="d"/> cells of arc back from one end of a laid cord (the far end if it is shorter).</summary>
        private static V2 BackAlong(List<V2> P, bool atEnd, double d)
        {
            double run = 0;
            int n = P.Count;
            for (int k = 1; k < n; k++)
            {
                V2 a = atEnd ? P[n - k] : P[k - 1], b = atEnd ? P[n - k - 1] : P[k];
                run += V2.Dist(a, b);
                if (run >= d) return b;
            }
            return atEnd ? P[0] : P[n - 1];
        }

        /// <summary>The art inset (cells) on the footprint side a cord enters through.</summary>
        internal static double ArtInset(MachineInfo m, V2 into)
        {
            if (into.X > 0.5) return m.InsetW;
            if (into.X < -0.5) return m.InsetE;
            if (into.Z > 0.5) return m.InsetS;
            return m.InsetN;
        }

        /// <summary>Owner round 2 (2026-10-04, station 4: "connectors not properly meeting the lightbulbs ... just go to the
        /// centroid of a building and be beneath them on the drawstack"): every cord into a machine runs on under its art to
        /// the footprint CENTROID, the last <see cref="CentroidApproach"/> cell straight along the way in (so the plug sits
        /// square at the end). The cord is printed at Conduits altitude, below every building, so the art hides the run and
        /// no art inset or misalignment can show. Points are inside the machine's own footprint by design.</summary>
        public const double CentroidApproach = 0.2;

        internal static V2 Centroid(MachineInfo m) => new V2(m.X0 + m.W / 2.0, m.Z0 + m.H / 2.0);

        /// <summary>The floor-art base for ordinary machines; feet and wall homes retain their own targets.</summary>
        internal static V2 ArtTarget(MachineInfo m) =>
            Centroid(m) + new V2(0, !m.Foot && !m.HasHome ? m.BaseDz : 0);

        /// <summary>Where a machine's cord ends: its wall cell's centre for a wall-mounted device, else its art base.</summary>
        internal static V2 Home(MachineInfo m) => m.HasHome ? new V2(m.HomeX + 0.5, m.HomeZ + 0.5) : ArtTarget(m);

        /// <summary>How far a sliding cord (BuildOptions.SlideUnder) keeps its diagonal past the plug point before it turns for
        /// the centroid: far enough that it crosses the footprint edge on the diagonal, clear of the side's port midpoints.</summary>
        public const double SlideCarry = 0.3;

        /// <summary>How far into a pole's or mast's cell its floor cord runs, under the foot of its art (MachineInfo.Foot), cells.</summary>
        public const double FootTuck = 0.15;

        /// <summary>A machine standing against the tip of the box arm its lead leaves by: the way that arm points (the lead goes straight on
        /// under the machine, IntoArt). Null: no box, or its arm does not run into the machine.</summary>
        private static V2? ArmInto(CordGraph g, CordEdge e, bool machineAtA, BuildOptions opt)
        {
            CordNode nd = g.Nodes[machineAtA ? e.A : e.B], box = g.Nodes[machineAtA ? e.B : e.A];
            // (never a pole or mast: its floor cord ends under its foot, the owner's sitting of 2026-11-08)
            if (!nd.IsMachine || nd.Machine == null || nd.Machine.Foot || nd.Machine.HasHome || nd.Machine.SidePorts) return null;
            if (box.Type != NodeType.Junction || box.IsBlob || opt.PileFor(box.Cell) == PileArt.Strips) return null;
            V2 arm = ArmDir(g, e, !machineAtA);
            V2 tipOfArm = box.Pos + arm * (StubArt.BoxArm * JunctionScale);
            return nd.Machine.Contains((tipOfArm + arm * 0.05).Floor) ? arm : (V2?)null;
        }

        private static List<V2> IntoArt(List<V2> P, bool atStart, MachineInfo m, bool slide = false, V2? armLine = null)
        {
            if (P.Count < 2) return P;
            V2 tip = atStart ? P[0] : P[P.Count - 1];
            V2 into = IntoMachine(m, tip);
            V2 c = ArtTarget(m);
            var ext = new List<V2>();
            // straight on from a box arm that ends at the machine's edge, as deep as the art's base and no lower than it (under the art): the
            // half cell from the arm's tip to the base, a quarter cell aside, could not leave the arm straight and still reach the base
            // (83 degrees off the arm on the owner's review map, in-game visit 1)
            if (armLine is V2 al && !m.Foot && !m.HasHome)
            {
                V2 on = tip + al * Math.Max(0.1, Dot(c - tip, al));
                if (m.Contains(on.Floor) && on.Z >= c.Z - 1e-9 && V2.Dist(on, c) <= 0.5 && Math.Abs(Dot(tip - on, al.Perp)) < 0.05)
                {
                    int ka = Math.Max(1, (int)Math.Ceiling(V2.Dist(tip, on) / 0.05));
                    for (int i = 1; i <= ka; i++) ext.Add(tip + (on - tip) * (i / (double)ka));
                    var oa = new List<V2>(P);
                    if (atStart) { ext.Reverse(); oa.InsertRange(0, ext); }
                    else oa.AddRange(ext);
                    return oa;
                }
            }
            if (m.Foot)
            {
                // a pole or mast: just in under its foot and no further (on to the centroid it ran up the pole's art: owner 2026-11-08)
                c = new V2(m.X0 + m.W / 2.0, m.Z0 + FootTuck);
                if (V2.Dist(tip, c) < 0.04) return P;      // already at the foot (laid there from a box beside the pole: EndPose)
                int kf = Math.Max(1, (int)Math.Ceiling(V2.Dist(tip, c) / 0.05));
                for (int i = 1; i <= kf; i++) ext.Add(tip + (c - tip) * (i / (double)kf));
                var of = new List<V2>(P);
                if (atStart) { ext.Reverse(); of.InsertRange(0, ext); }
                else of.AddRange(ext);
                return of;
            }
            if (CordGraph.BaseLampApproach(m))
            {
                // The entry is padded outside the footprint. Start the hidden
                // extension on its boundary, then run directly to the base.
                // Every added point stays in the footprint's X range and at
                // or below base height; there is no final hook or overrun.
                V2 edge = tip.Z < m.Z0 && c.Z > tip.Z
                    ? tip + (c - tip) * ((m.Z0 - tip.Z) / (c.Z - tip.Z))
                    : new V2(Geo.Clamp(tip.X, m.X0, m.X0 + m.W),
                        Geo.Clamp(tip.Z, m.Z0, c.Z));
                if (V2.Dist(tip, edge) > 1e-9) ext.Add(edge);
                int steps = Math.Max(1, (int)Math.Ceiling(V2.Dist(edge, c) / 0.05));
                for (int i = 1; i <= steps; i++)
                {
                    V2 q = edge + (c - edge) * (i / (double)steps);
                    V2 previous = ext.Count > 0 ? ext[ext.Count - 1] : tip;
                    if (V2.Dist(previous, q) > 1e-9) ext.Add(q);
                }
                var lamp = new List<V2>(P);
                if (atStart) { ext.Reverse(); lamp.InsertRange(0, ext); }
                else lamp.AddRange(ext);
                return lamp;
            }
            if (CordEntry.AtCorners(m.DefName) && !m.HasHome)
            {
                // a device with a pipe port on every side (a pump): straight on from the corner to the middle, between two pipe arms. The run
                // to the middle is IN VIEW between the arms of such art, so it takes no turn onto the way in: the last CentroidApproach cell
                // lay on a port's arm, and the cord read as coming in through a pipe connector (owner, walk of 0.3.0 station 47,
                // 2026-12-01: "the cable is NOT handled right"). Its plug lies on the same line (EndDecor), so SeatPlugTails keeps the run.
                int kc = Math.Max(1, (int)Math.Ceiling(V2.Dist(tip, c) / 0.05));
                for (int i = 1; i <= kc; i++) ext.Add(tip + (c - tip) * (i / (double)kc));
            }
            else
            {
                if (slide)
                {
                    // Ordinary machines carry their diagonal under the flange.
                    V2 dia = CordGraph.SlideArrive(m, tip, into), mid = tip + dia * SlideCarry;
                    int k0 = Math.Max(1, (int)Math.Ceiling(SlideCarry / 0.05));
                    for (int i = 1; i <= k0; i++) ext.Add(tip + (mid - tip) * (i / (double)k0));
                    tip = mid;
                }
                // Continue along the actual way in to the art base. In particular,
                // do not add a cardinal hook over the last CentroidApproach cells.
                double approach = CentroidApproach;
                V2 pre = c - into * approach;
                double d1 = V2.Dist(tip, pre);
                int k1 = Math.Max(1, (int)Math.Ceiling(d1 / 0.05));
                for (int i = 1; i <= k1; i++) ext.Add(tip + (pre - tip) * (i / (double)k1));
                for (double d = 0.05; d < approach - 0.02; d += 0.05) ext.Add(pre + into * d);
                ext.Add(c);
            }
            if (m.HasHome)
            {
                // on from the device's own cell straight into its wall, ending under the wall's centre
                V2 h = Home(m);
                double d2 = V2.Dist(c, h);
                int k2 = Math.Max(1, (int)Math.Ceiling(d2 / 0.05));
                for (int i = 1; i <= k2; i++) ext.Add(c + (h - c) * (i / (double)k2));
            }
            var body = new List<V2>(P);
            if (atStart) body.Reverse();
            List<V2> o = CutJointLoop(body, ext);
            if (atStart) o.Reverse();
            return o;
        }

        /// <summary>How far either side of the joint <see cref="CutJointLoop"/> looks for the cord crossing itself, cells.</summary>
        public const double JointLoopLook = 0.6;

        /// <summary>The cusp of the owner's shot 2026-11-08 121523 (a nib where a cord crosses itself): a lay that ran on past its plug
        /// point into the machine and came back left a 0.16-cell loop where the run on under the art (<paramref name="ext"/>) set off from
        /// the tip (lab: the same 86/139 deg nib at one machine of each of the four played colonies). Where the run on crosses the body's
        /// last <see cref="JointLoopLook"/> cell, the body stops at the crossing and goes straight on into the run. body ends at the tip.</summary>
        internal static List<V2> CutJointLoop(List<V2> body, List<V2> ext)
        {
            var e = new List<V2>(ext.Count + 1) { body[body.Count - 1] };
            e.AddRange(ext);
            int lo = body.Count - 2;
            double acc = 0;
            while (lo > 0 && acc < JointLoopLook) { acc += V2.Dist(body[lo - 1], body[lo]); lo--; }
            double ea = 0;
            for (int j = 0; j + 1 < e.Count && ea < JointLoopLook; ea += V2.Dist(e[j], e[j + 1]), j++)
                for (int i = lo; i + 2 < body.Count; i++)   // not the body's last segment: it shares the tip with e's first
                {
                    if (!CordShape.Cross(body[i], body[i + 1], e[j], e[j + 1], out V2 x)) continue;
                    var cut = body.GetRange(0, i + 1);
                    if (V2.Dist(cut[cut.Count - 1], x) > 1e-9) cut.Add(x);
                    cut.AddRange(e.GetRange(j + 1, e.Count - j - 1));
                    return cut;
                }
            body.AddRange(ext);
            return body;
        }

        public const double PastFaceDepth = 0.03;

        /// <summary>How far past the face a cord runs on under an impassable building that is no wall (BlockKind.Cover) where no conduit runs on
        /// under it: to the middle of the edge cell. Over conduits it follows them (CordGraph.CoverDepth).</summary>
        public const double UnderCoverDepth = 0.5;

        /// <summary>The device stub's little box: drawn this far back from the face, at this scale; its arm reaches DeviceBoxArm from its middle
        /// (55.5 px of 128 at the box's scale, selftest_gss_junction_necks.py).</summary>
        public const double DeviceBoxBack = 0.2, DeviceBoxScale = 0.6, DeviceBoxArm = 55.5 / 128.0 * DeviceBoxScale;
        /// <summary>The device stub's strip: its centre this far back off the face, lying along the cord with its lead (+X) toward it.</summary>
        public const double DeviceStripBack = 0.45, DeviceStripScale = 0.8;
        internal static V2 DeviceStripLeadTip(V2 face, V2 into, V2? lead = null)
        {
            V2 x = lead ?? -into, z = new V2(-x.Z, x.X);
            return face - into * DeviceStripBack + x * (StripLeadX * DeviceStripScale) + z * (StripLeadZ * DeviceStripScale);
        }
        /// <summary>The device box's one arm, art -X (CordDecal.Ports).</summary>
        public const int DeviceBoxPorts = 4;

        /// <summary>Round 3: under the side-view plug of a Modern cord plugged into a side or the hidden north face of a wall, the cord runs dead
        /// straight along into for the plug's whole length (head face to boot end), so nothing of a bend shows past the plug's body.</summary>
        private static List<V2> WallPlugTail(List<V2> P, bool atStart, CordNode nd, BuildOptions opt)
        {
            if (P.Count < 2 || nd.Type != NodeType.StubWall || nd.Into.Len < 0.5 || opt.PileFor(nd.Cell) != PileArt.Strips
                || WallMount.FaceOf(nd.Into) == WallFaceKind.South) return P;
            double L = (CordAudit.PlugFaceU + 0.14) * WallPlugScale;
            var o = new List<V2>(P);
            if (atStart) o.Reverse();
            V2 tip = o[o.Count - 1];
            double Back(V2 q) => (tip.X - q.X) * nd.Into.X + (tip.Z - q.Z) * nd.Into.Z;
            while (o.Count > 2 && Back(o[o.Count - 2]) < L) o.RemoveAt(o.Count - 2);
            o.RemoveAt(o.Count - 1);
            V2 start = tip - nd.Into * L;
            int k = Math.Max(2, (int)Math.Ceiling(L / 0.04));
            for (int i = 0; i <= k; i++) o.Add(start + nd.Into * (L * i / k));
            if (atStart) o.Reverse();
            return o;
        }

        private static List<V2> PastFace(List<V2> P, bool atStart, CordNode nd)
        {
            if (P.Count < 2 || !(nd.Type == NodeType.StubWall || nd.Type == NodeType.StubRock || nd.Type == NodeType.StubCover) || nd.Into.Len < 0.5) return P;
            V2 tip = atStart ? P[0] : P[P.Count - 1];
            V2 to = nd.Face + nd.Into * (nd.Type == NodeType.StubCover ? nd.Under : PastFaceDepth);
            double along = (to.X - tip.X) * nd.Into.X + (to.Z - tip.Z) * nd.Into.Z;
            if (along <= 0.005) return P;
            var o = new List<V2>(P);
            int k = Math.Max(1, (int)Math.Ceiling(along / 0.04));
            var ext = new List<V2>();
            for (int i = 1; i <= k; i++) ext.Add(tip + nd.Into * (along * i / k));
            if (atStart) { ext.Reverse(); o.InsertRange(0, ext); } else o.AddRange(ext);
            return o;
        }

        /// <summary>Points from one end of P whose arc length stays within len (at least 3), never more than half the strand's arc length.</summary>
        internal static int TailCount(List<V2> P, bool atStart, double len)
        {
            int n = P.Count;
            if (n < 6) return 0;
            // Local repairs change sampling density; half the vertices is not half the cord.
            double limit = Math.Min(len, Geo.Length(P) * 0.5);
            double acc = 0;
            int c = 1;
            for (int k = 1; k < n; k++)
            {
                int i = atStart ? k : n - 1 - k, j = atStart ? k - 1 : n - k;
                acc += V2.Dist(P[i], P[j]);
                if (acc > limit) break;
                c++;
            }
            return c >= 3 ? c : 0;
        }

        /// <summary>Cut-end fray geometry: matches the drawn strand width (0.08 * 27/32 = 0.0675 cells vs 11/64 jacket stem),
        /// crops off the long rigid jacket sleeve (u &lt; FrayU0) and places the cut rim right at the cord's tip extending forward
        /// along its exact last-segment tangent (RIMMANDRAKE_FIX_GIMMESOMESLACK_WALK_FAULTS_HE_SAW_AT_FIRST_GLANCE).</summary>
        public const double FrayScale = 0.39, FrayU0 = 0.56, FrayOverlap = 0.025;

        internal static V2 TipDir(List<V2> P, bool atStart)
        {
            if (P == null || P.Count < 2) return new V2(1, 0);
            if (atStart)
            {
                for (int i = 1; i < P.Count; i++)
                {
                    V2 d = P[0] - P[i];
                    if (d.Len > 1e-6) return d.Norm();
                }
                return new V2(1, 0);
            }
            for (int i = P.Count - 2; i >= 0; i--)
            {
                V2 d = P[P.Count - 1] - P[i];
                if (d.Len > 1e-6) return d.Norm();
            }
            return new V2(1, 0);
        }

        internal static CordDecal MakeFray(DecalKind kind, V2 tip, V2 dir, bool onWhip)
        {
            V2 u = dir.Len > 1e-6 ? dir.Norm() : new V2(1, 0);
            double span = 1.0 - FrayU0;
            double sx = FrayScale * span;
            V2 pos = tip + u * (sx * 0.5 - FrayOverlap);
            return new CordDecal(kind, pos, Math.Atan2(u.Z, u.X), FrayScale)
            {
                OnWhip = onWhip,
                Squash = span,
                U0 = FrayU0,
                U1 = 1.0,
                V0 = 0.0,
                V1 = 1.0,
            };
        }

        private static void AlignFrayDecals(LaidPiece piece, CordNode na, CordNode nb, Func<Cell, bool> isLive)
        {
            if (piece.Strands.Count == 0 || piece.Decals.Count == 0) return;
            for (int k = 0; k < piece.Decals.Count; k++)
            {
                CordDecal d = piece.Decals[k];
                if (d.Kind != DecalKind.FrayDead && d.Kind != DecalKind.FrayLive) continue;
                double best = double.MaxValue;
                V2 bestTip = d.Pos, bestDir = new V2(Math.Cos(d.Angle), Math.Sin(d.Angle));
                bool bestWhip = d.OnWhip;
                foreach (CordStrand s in piece.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 2) continue;
                    foreach (bool atStart in new[] { true, false })
                    {
                        CordNode nd = atStart ? na : nb;
                        if (nd.Type != NodeType.Terminal || nd.Seam) continue;
                        if (atStart ? s.DiveA : s.DiveB) continue;
                        V2 t = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1];
                        double dist = V2.Dist(t, d.Pos);
                        if (dist < best)
                        {
                            best = dist;
                            bestTip = t;
                            bestDir = TipDir(s.Pts, atStart);
                            bestWhip = d.Kind == DecalKind.FrayLive && (atStart ? s.WhipA > 0 : s.WhipB > 0);
                        }
                    }
                }
                if (best < 1.0)
                    piece.Decals[k] = MakeFray(d.Kind, bestTip, bestDir, bestWhip);
            }
        }

        private static double EndAngle(List<V2> P, bool atStart)
        {
            V2 a, b;
            if (P.Count < 2) return 0;
            if (atStart) { a = P[Math.Min(3, P.Count - 1)]; b = P[0]; }
            else { a = P[Math.Max(0, P.Count - 4)]; b = P[P.Count - 1]; }
            V2 d = b - a;
            return Math.Atan2(d.Z, d.X);
        }

        /// <summary>The way a device stub's box points its one arm: at the conduit cell the run comes from when that lies beside the stub's own cell
        /// (the run turns the corner there), else straight out from the machine.</summary>
        private static V2 DeviceArm(CordGraph g, CordEdge e, bool atA, CordNode nd)
        {
            V2 outv = nd.Into * -1;
            VId s = atA ? e.A : e.B;
            if (s.T != 's') return outv;
            Cell w = s.A;
            int n = e.Via.Count;
            VId At(int k) => k < n ? (atA ? e.Via[k] : e.Via[n - 1 - k]) : (atA ? e.B : e.A);
            int i = n > 0 && At(0).T == 'c' && At(0).A == w ? 1 : 0;
            if (i == 0) return outv;
            VId p = At(i);
            Cell pc;
            if (p.T == 'c') pc = p.A;
            else if (g.Nodes.TryGetValue(p, out CordNode pn) && (pn.Type == NodeType.Junction || pn.Type == NodeType.Terminal) && !pn.IsBlob) pc = pn.Cell;
            else return outv;
            int dx = pc.X - w.X, dz = pc.Z - w.Z;
            if (Math.Abs(dx) + Math.Abs(dz) != 1) return outv;
            var d = new V2(dx, dz);
            return Dot(d, nd.Into) > 0.5 ? outv : d;
        }

        /// <summary>How far past the face a cord runs on under what it goes into, where a junction's own arm is its fitting (EndPose).</summary>
        public const double StubDip = CordEndAudit.SlopeChord + CordLiveEnd.Step;

        /// <summary>Whether a device stub wears the look's small one-arm box: every look but Modern, and Modern too where the stub's cord
        /// runs to a cut end in the stub's own cell (the strip is most of a cell long: with a cut end's run in the same cell it has no room;
        /// 16 such cords off their strip's lead over the random worlds). Else Modern's strip.</summary>
        private static bool DeviceWearsBox(CordGraph g, CordEdge e, CordNode nd, BuildOptions opt)
        {
            if (opt.PileFor(nd.Cell) != PileArt.Strips) return true;
            CordNode a = g.Nodes[e.A], b = g.Nodes[e.B];
            CordNode other = ReferenceEquals(a, nd) ? b : a;
            return other.Type == NodeType.Terminal && !other.Seam && other.Cell == nd.Cell;
        }

        /// <summary>Whether a stub's cord runs to a junction, or to another stub, in the stub's own cell: the cord has no cell of its own to
        /// arrive in, and the fitting it would wear there has no room for its straight run.</summary>
        private static bool AtOwnJunction(CordGraph g, CordEdge e, CordNode nd)
        {
            CordNode a = g.Nodes[e.A], b = g.Nodes[e.B];
            CordNode other = ReferenceEquals(a, nd) ? b : a;
            return (other.Type == NodeType.Junction || other.IsStub) && other.Cell == nd.Cell;
        }

        private static void EndDecor(CordWorld w, CordGraph g, CordEdge e, VId v, CordNode nd, LaidPiece piece, bool atStart, BuildOptions opt,
                                     Func<Cell, bool> isLive)
        {
            if (piece.Strands.Count == 0) return;
            CordStrand firstStrand = piece.Strands.FirstOrDefault(s => !(atStart ? s.DiveA : s.DiveB)) ?? piece.Strands[0];
            List<V2> first = firstStrand.Pts;
            V2 tip = atStart ? first[0] : first[first.Count - 1];
            if (nd.IsMachine)
            {
                // one plug per end, at the footprint centroid where every strand converges (round 2), its head pointing
                // INTO the machine along the cord's last straight run; drawn under the building like the cord
                // round 3: the strand end that lies AT the machine (shots 03/06: a strip-to-device lead in one cell runs machine-to-strip against
                // the piece's a->b, and its plug was drawn at the strip pointing into the strip's end, a doubled lead)
                MachineInfo mi = nd.Machine;
                // The cord already runs into the lamp base through IntoArt; its connector is hidden by the lamp.
                if (mi != null && (mi.Kind == MachineKind.Lamp || CordGraph.BaseLampApproach(mi))) return;
                // a power switch's own stub is the connector the cord goes into (owner 2026-11-16): no plug of ours beside it
                if (mi != null && mi.SidePorts) return;
                bool atS = atStart;
                // an end that goes into a wall is the wall fitting's, never the machine's: a lamp on the far side of the wall ends in the wall cell,
                // half a cell outside its own footprint, as near as the plate its cord comes through by (in-game visit 1 of 0.2.0)
                if (firstStrand.DiveA != firstStrand.DiveB)
                {
                    atS = firstStrand.DiveB;
                    // it stands at the plate itself: the wall's plug is the one it wears (a second one lay on it, its cord off to the side)
                    V2 wall = atS ? first[first.Count - 1] : first[0], next = atS ? first[first.Count - 2] : first[1], into = Snap4(wall - next);
                    if (DeviceAtFace(nd, wall - into * PastFaceDepth, into)) return;
                }
                else if (mi != null)
                {
                    double RectD(V2 q) => Math.Max(Math.Max(mi.X0 - q.X, q.X - (mi.X0 + mi.W)), Math.Max(mi.Z0 - q.Z, q.Z - (mi.Z0 + mi.H)));
                    // a wall lamp's cord ends in its wall cell, half a cell outside its footprint, and the strip socket it comes from can stand nearer
                    // that footprint (in-game visit 2 of 0.2.0): its end is the one at its home
                    V2 home = Home(mi);
                    atS = mi.HasHome ? V2.Dist(first[0], home) <= V2.Dist(first[first.Count - 1], home) : RectD(first[0]) <= RectD(first[first.Count - 1]);
                }
                tip = atS ? first[0] : first[first.Count - 1];
                V2 a = atS ? first[Math.Min(first.Count - 1, 1)] : first[Math.Max(0, first.Count - 2)];
                // a corner-entry device's plug lies on its cord's own diagonal, between two pipe arms: squared to a side it lay along a pipe arm,
                // and SeatPlugTails then laid the cord's last third of a cell along that arm (station 47, 2026-12-01)
                V2 plugInto = mi != null && CordEntry.AtCorners(mi.DefName) && (tip - a).Len > 1e-9 ? (tip - a).Norm() : Snap4(tip - a);
                piece.Decals.Add(new CordDecal(DecalKind.Plug, tip - plugInto * (PlugScale * 0.25), Math.Atan2(plugInto.Z, plugInto.X), PlugScale));
            }
            else if (nd.Type == NodeType.Junction && opt.PileFor(nd.Cell) == PileArt.Strips)
            {
                // Only an end with a socket wears a plug.
                StripPose sp = PoseStrip(g, v, opt.Seed);
                V2 ad = ArmDir(g, e, atStart);
                int socket = StripSocketFor(g, v, e, atStart, sp);
                // square onto the socket whatever the bundle's last point did: one plug, on the art's own plug
                Cell arm = new Cell((int)ad.X, (int)ad.Z);
                // round 3: the plug stands ON the socket seen from above, covering it; its boot points the way the cord leaves
                if (socket >= 0)
                {
                    StripSocketPose(g, e, atStart, opt, sp, arm, socket, out _, out V2 u);
                    piece.Decals.Add(new CordDecal(DecalKind.PlugTop, sp.SocketAt(socket), Math.Atan2(u.Z, u.X), PlugTopScale));
                }
            }
            else if (nd.Type == NodeType.Tangle && opt.PileFor(nd.Cell) == PileArt.Strips)
            {
                // round 5: a cord entering a strip pile plugs into its socket like the pile's own cables; round 3: face-on, on the port's socket
                List<PilePort> ports = PortsOf(PileConnectors(w, nd, opt, true, IncidentEnds(g, v).Count));
                foreach (CordStrand s in piece.Strands)
                {
                    if (atStart ? s.DiveA : s.DiveB) continue;
                    V2 t = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1];
                    V2 a = atStart ? s.Pts[Math.Min(s.Pts.Count - 1, 1)] : s.Pts[Math.Max(0, s.Pts.Count - 2)];
                    V2 outv = (a - t).Norm();
                    if (ports.Count > 0)
                    {
                        PilePort q = ports.OrderBy(o => V2.Dist(o.Tip, t)).First();
                        if (V2.Dist(q.Tip, t) < 0.05) outv = q.Out;
                    }
                    piece.Decals.Add(new CordDecal(DecalKind.PlugTop, t - outv * PlugTopReach, Math.Atan2(outv.Z, outv.X), PlugTopScale));
                }
            }
            else if (nd.Type == NodeType.Terminal && !nd.Seam)      // A3: a ring's seam is not an end
            {
                bool liveEnd = isLive(nd.Cell);
                foreach (CordStrand s in piece.Strands)
                {
                    if (atStart ? s.DiveA : s.DiveB) continue;
                    V2 t = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1];
                    bool onWhip = false;
                    if (liveEnd && !s.OverFace)
                    {
                        int cnt = TailCount(s.Pts, atStart, CordMotion.WhipLen);
                        if (atStart) s.WhipA = cnt; else s.WhipB = cnt;
                        onWhip = cnt > 0;
                    }
                    piece.Decals.Add(MakeFray(liveEnd ? DecalKind.FrayLive : DecalKind.FrayDead, t, TipDir(s.Pts, atStart), onWhip));
                }
                piece.Ends.Add(new CordEnd { Tip = tip, Dir = new V2(nd.Out.X, nd.Out.Z), NetCell = nd.Cell, Wall = false });
            }
            else if (nd.IsStub)
            {
                double ang = Math.Atan2(nd.Into.Z, nd.Into.X);
                V2 hole = nd.Face + nd.Into * 0.04;
                // round 4 (owner 2026-10-04: "They should look mounted ON the wall"): the plate / hole is drawn INSIDE the wall
                // cell, on the face it belongs to, cropped to the plate (WallMount): the visible south face shows it whole in
                // its band; an edge-on side face or the hidden north face shows a thin strip. Nothing lands on the open floor.
                if (nd.Type == NodeType.StubWall && opt.PileFor(nd.Cell) == PileArt.Strips)
                {
                    // round 3 (owner 2026-11-08 5:18 PM: "for the modern look, they should PLUG into the wall, not just vanish into a hole"): a wall
                    // outlet with the plug seated in it. On the visible south face the outlet art carries the plug, its boot at the face line
                    // where the cord arrives; on a side or the hidden north face the plug stands out of the face, seen side-on, the cord in its back
                    int outlet = piece.Decals.Count;
                    piece.Decals.Add(WallMount.OutletDecal(nd.Face, nd.Into));
                    if (WallMount.FaceOf(nd.Into) != WallFaceKind.South)
                        foreach (CordStrand s in piece.Strands)
                        {
                            if (atStart ? s.DiveA : s.DiveB) continue;
                            V2 t = atStart ? s.Pts[0] : s.Pts[s.Pts.Count - 1];
                            V2 sd = Side(nd.Into);
                            V2 headFace = nd.Face + nd.Into * WallPlugSeat(nd.Into) + sd * ((t - nd.Face).X * sd.X + (t - nd.Face).Z * sd.Z);
                            piece.Decals.Add(WallPlug(headFace, nd.Into));
                        }
                    MarkPlugged(piece, outlet, nd.Into);
                    hole = nd.Face;
                }
                else if (nd.Type == NodeType.StubWall || nd.Type == NodeType.StubRock)
                {
                    CordDecal plate = WallMount.EntryDecal(nd.Type == NodeType.StubWall ? DecalKind.StubWall : DecalKind.StubRock, nd.Face, nd.Into);
                    piece.Decals.Add(plate);
                    hole = WallMount.Socket(plate);
                }
                // a run that goes under a machine right at a junction: the junction's own arm reaches the machine's face and is the fitting
                // (as at a wall); a box or strip of its own would lie on top of the junction's
                else if (nd.Type == NodeType.StubDevice && AtOwnJunction(g, e, nd)) { }
                else if (nd.Type == NodeType.StubDevice && !DeviceWearsBox(g, e, nd, opt))
                {
                    // the strip's LEDs read the net (phase 1b B6): lit when live, dark when not
                    V2 lead = DeviceArm(g, e, atStart, nd);
                    piece.Decals.Add(new CordDecal(isLive(nd.Cell) ? DecalKind.PowerStrip : DecalKind.PowerStripDark, nd.Face - nd.Into * DeviceStripBack, Math.Atan2(lead.Z, lead.X), DeviceStripScale));
                    piece.LiveKeys.Add(nd.Cell);
                }
                else if (nd.Type == NodeType.StubDevice)
                    // no strips outside the modern look (B1/B15): the cord ends in a small junction box, an arm along it. The box draws
                    // that one arm only (art -X, toward the cord; the others would be bare stubs: RIMMANDRAKE_FINISH_SLACK_TONIGHT_TWO_DECIDERS_RED_AT_CERTIFICATE)
                {
                    V2 da = DeviceArm(g, e, atStart, nd);      // the art's one arm (-X) along it
                    piece.Decals.Add(new CordDecal(DecalKind.JunctionTin, nd.Face - nd.Into * DeviceBoxBack, Math.Atan2(-da.Z, -da.X), DeviceBoxScale) { Ports = DeviceBoxPorts });
                }
            }
        }

        /// <summary>Lay a strand's slack; if it comes out running back alongside itself (<see cref="CordShape.Doubled"/>), so that one cord reads as three, or goes under a door its route
        /// does not run through (<see cref="CordShape.DoorStrays"/>), so that it reads as more cables out of that doorway, or under a machine or furniture it does not need to cross, lay it again on the next draw with a little less slack, and keep
        /// the first that reads as one cord, or the least wrong, a stray door counting first. Try 0 is the old draw, so a cord that was fine has not moved. <paramref name="section"/> is a diving cord's surface section.</summary>
        private static List<V2> SprawlOnce(CordWorld w, List<V2> P, List<V2> plan, LayParams prm, double slack, double maxExtra, ulong seed, string key, int i, int n, int? section, out SettleStats settle)
        {
            List<V2> best = null;
            SettleStats bestSettle = null;
            int bestStrays = int.MaxValue;
            double bestD = double.MaxValue;
            for (int t = 0; t < SlackRetries; t++)
            {
                double k = 1 - 0.1 * t;
                CordRng bundle = section.HasValue ? (t == 0 ? CordRng.Of(seed, "bundle", key, section.Value) : CordRng.Of(seed, "bundle", key, section.Value, t))
                    : (t == 0 ? CordRng.Of(seed, "bundle", key) : CordRng.Of(seed, "bundle", key, t));
                CordRng strand = section.HasValue ? (t == 0 ? CordRng.Of(seed, "strand", key, i, section.Value) : CordRng.Of(seed, "strand", key, i, section.Value, t))
                    : (t == 0 ? CordRng.Of(seed, "strand", key, i) : CordRng.Of(seed, "strand", key, i, t));
                List<V2> Q = CordLayer.Sprawl(w, P, prm, slack * k, maxExtra * k, bundle, strand, n, out SettleStats st);
                double d = CordShape.Doubled(Q);
                int rings = CordShape.RingReturns(w, Q, out int atDoors), hard = CordShape.DoorStrays(w, Q, plan) + CordShape.MachineStrays(w, Q, plan) + CordShape.FurnitureStrays(w, Q, plan) + atDoors, strays = hard + rings - atDoors;
                if (strays < bestStrays || (strays == bestStrays && d < bestD)) { best = Q; bestStrays = strays; bestD = d; bestSettle = st; }
                if (strays == 0 && d <= CordShape.DoubledMax) break;
                // on a long cord a coil at its own end is worth a few more draws, not six: each is a settle, and a long one is what a frame's budget feels. A coil at a door gets all six
                if (t + 1 >= SoftRetries && hard == 0 && d <= CordShape.DoubledMax && Q.Count > SoftRetryPoints) break;
            }
            settle = bestSettle;
            return best;
        }

        private const int SlackRetries = 6, SoftRetries = 3, SoftRetryPoints = 500;

        /// <summary>How far from its ends a strand's corners are left alone: a dead end's limp curl is a corner on purpose, and a live end sticks straight out.</summary>
        /// <summary>How much of a strand's end <see cref="CordShape.Fair"/> leaves as laid: a cut end's whole straight run or limp curl, else the fitting's own straight bit.</summary>
        private static double FairPin(CordNode nd, Func<Cell, bool> isLive) =>
            nd.Type == NodeType.Terminal && !nd.Seam ? (isLive(nd.Cell) ? 0.6 : 1.0)
                : CordGraph.BaseLampApproach(nd.IsMachine ? nd.Machine : null) ? 0.3 : 0.2;

        private static double LimpSkip(CordNode na, CordNode nb, Func<Cell, bool> isLive) =>
            (na.Type == NodeType.Terminal && !na.Seam) || (nb.Type == NodeType.Terminal && !nb.Seam) ? 1.0 : 0.25;

        /// <summary>A place a pile cable plugs in: the point its end lands on and the direction it leaves in.</summary>
        public struct PilePort
        {
            internal V2 Tip, Out;
            public int Connector;
        }

        // PowerStrip art (64x32, drawn 0.9 x 0.45): four sockets along its long axis. PROVISIONAL, read off the PNG.
        public static readonly double[] StripSockets = { -0.22, -0.08, 0.06, 0.20 };
        public const double StripScale = 0.9, PilePlugScale = 0.42;

        /// <summary>Every strip's own lead as a port: its tip under the strip's end cap (the stub the art draws, StubArt's "strip lead"), the
        /// lead running on along the strip. In decal order.</summary>
        public static List<PilePort> LeadsOf(List<CordDecal> ds)
        {
            var leads = new List<PilePort>();
            for (int i = 0; i < ds.Count; i++)
            {
                if (ds[i].Kind != DecalKind.PowerStrip && ds[i].Kind != DecalKind.PowerStripDark) continue;
                V2 along = CordAudit.Dir(ds[i].Angle);
                leads.Add(new PilePort { Tip = ds[i].Pos + along * (StripLeadX * ds[i].Scale), Out = along, Connector = i });
            }
            return leads;
        }

        /// <summary>The ports of every connector decal in a pile (junction arms, strip sockets), in decal order.</summary>
        public static List<PilePort> PortsOf(List<CordDecal> ds)
        {
            var ports = new List<PilePort>();
            for (int i = 0; i < ds.Count; i++)
            {
                CordDecal d = ds[i];
                if (d.Kind == DecalKind.JunctionTin || d.Kind == DecalKind.JunctionTape)
                {
                    bool tape = d.Kind == DecalKind.JunctionTape;
                    V2 jp = d.Pos + CordAudit.Rot(new V2(0, tape ? TapeAnchorZ * d.Scale : 0), d.Angle);
                    double[] arms = tape ? new[] { 0, Math.PI, -Math.PI / 2 } : new[] { 0, Math.PI / 2, Math.PI, -Math.PI / 2 };
                    foreach (double a in arms)
                    {
                        V2 o = CordAudit.Dir(a + d.Angle);
                        ports.Add(new PilePort { Tip = jp + o * (ArmTuck * d.Scale), Out = o, Connector = i });
                    }
                }
                else if (d.Kind == DecalKind.PowerStrip || d.Kind == DecalKind.PowerStripDark)
                {
                    V2 along = CordAudit.Dir(d.Angle), side = along.Perp;
                    for (int k = 0; k < StripSockets.Length; k++)
                    {
                        V2 o = k % 2 == 0 ? side : -side;
                        // the plug's head face sits on the socket; the cable leaves the plug's tail
                        // round 3: the socket centres of the 256x128 art (the junction strip's StripHeads), a plug seated face-on over each
                        V2 socket = d.Pos + along * (StripHeads[k] * d.Scale) + side * (StripHeadZ * d.Scale);
                        ports.Add(new PilePort { Tip = socket + o * PlugTopReach, Out = o, Connector = i });
                    }
                }
            }
            return ports;
        }

        /// <summary>Pile connector box scale (round 5: thicker boxes over thinner wires) and the jitter that breaks the grid
        /// (owner 2026-10-04: "an unwelcome grid-like nature to the joining boxes sitting on the pile. Should be more randomly
        /// aligned"): each box is moved up to <see cref="PileJitter"/> off its cell centre, turned to any angle and scaled
        /// within <see cref="PileScaleLo"/>..<see cref="PileScaleHi"/> of <see cref="PileJunctionScale"/>.</summary>
        public const double PileJunctionScale = 1.05, PileJitter = 0.32, PileScaleLo = 0.82, PileScaleHi = 1.12;

        /// <summary>The most cables a pile draws (each joins two connector ports).</summary>
        public const int MaxPileCables = 24;

        /// <summary>THE grid-heap density knob: the share of the old connector and cable counts a pile draws (1 = the heap the owner called
        /// overkill). Owner, live sitting 2026-11-08 12:20 PM: "The massive tangle shown for the grid is indeed a bit excessive. I did want a
        /// tangled rats-nest of wires, but that's overkill." At 0.35 (with the floors of 3 boxes and HeapMinCables) the sitting's grid heaps draw
        /// 5 boxes and 9 cables in Scrapper (was 13 and 23) and 3 strips and 6 cables in Modern (was 7 and 14), SittingChecks' heap lines.</summary>
        public const double HeapDensity = 0.35;
        /// <summary>The fewest cables a heap draws (fewer if the old count was fewer): the owner still wants "a tangled rats-nest of wires" (2026-11-08).</summary>
        public const int HeapMinCables = 6;

        /// <summary>The connectors (junction boxes or strips) of a pile, deterministic from the seed and the pile's cells. Shared
        /// by <see cref="TanglePiece"/> and the cords that enter the pile (they plug into one of these ports, round 5).</summary>

        /// <summary>From a wall's face to the tip of the heap box arm facing it: the cord's end in the plate (0.06 inside the face), then the slope
        /// rule's chord and a sample for each of the two fittings.</summary>
        private const double FacingGap = 0.06 + 2 * (CordEndAudit.SlopeChord + CordLiveEnd.Step);

        internal static List<CordDecal> PileConnectors(CordWorld w, CordNode nd, BuildOptions opt, bool lit, int incoming = 0)
        {
            List<Cell> comp = nd.Cells;
            bool strips = opt.PileFor(nd.Cell) == PileArt.Strips;
            CordRng rc = CordRng.Of(opt.Seed, "pilecon", nd.Cell.X, nd.Cell.Z);
            var cells = new List<Cell>(comp);
            for (int i = cells.Count - 1; i > 0; i--) { int j = rc.Int(0, i); Cell t = cells[i]; cells[i] = cells[j]; cells[j] = t; }
            // a strip every four cells: at one in seven the Modern heap was a thin net of a few cords between four strips beside the junction looks' dense
            // boxes (dense_grid_reads_as_tangle; the owner: "a huge tangle of nasty wires and power strips all swirled together terribly")
            int want = strips ? Math.Max(2, 1 + (int)(comp.Count / 4 * HeapDensity)) : Math.Max(3, 1 + (int)(comp.Count / 2 * HeapDensity));   // still MANY boxes (review 1, B2)
            // Internal cables need another strip to connect to. Reserve two sockets on
            // EVERY strip for them; incoming graph ends use the remaining capacity.
            if (strips) want = Math.Max(want, (incoming + StripHeads.Length - 3) / (StripHeads.Length - 2));
            var cons = new List<CordDecal>();
            int portsSoFar = 0;
            // a run that goes into a wall or rock from one of the heap's own cells: its cord is half a cell long, with no room to come round to a
            // box lying any way. The heap keeps a box facing that wall, an arm in line with the wall's plate, and the cord runs straight between
            // them (random world 96: 56 degrees off the nearest box's arm). Read off the ground alone, as the rest of the heap is
            if (!strips)
                foreach (Cell c in comp)
                    foreach (Cell dd in Cell.Dirs4)
                    {
                        Cell hid = c + dd;
                        if (!w.InBounds(hid) || !w.IsConduit(hid) || !w.IsBuried(hid)) continue;
                        BlockKind k = w.BuriedKind(hid);
                        if (k != BlockKind.Wall && k != BlockKind.Rock && k != BlockKind.Cover) continue;
                        var into = new V2(dd.X, dd.Z);
                        double fsc = PileJunctionScale * PileScaleLo;
                        V2 at = c.Centre + into * (0.5 - FacingGap - StubArt.BoxArm * fsc);
                        var d = new CordDecal(DecalKind.JunctionTin, at, Math.Atan2(into.Z, into.X), fsc);
                        List<PilePort> mine = PortsOf(new List<CordDecal> { d });
                        if (mine.Any(q => !w.IsWalkable(q.Tip.Floor)) || cons.Any(o => V2.Dist(o.Pos, at) < 0.45)) continue;
                        portsSoFar += mine.Count;
                        cons.Add(d);
                    }
            foreach (Cell c in cells)
            {
                if (cons.Count >= want) break;
                // irregular, never a grid: off-centre, any angle, a little bigger or smaller (round 5)
                V2 at = c.Centre + new V2(rc.Range(-PileJitter, PileJitter), rc.Range(-PileJitter, PileJitter));
                double rawAng = rc.Range(0, 2 * Math.PI);
                double ang = strips
                    ? Math.Floor(rawAng / (Math.PI / 2.0)) * (Math.PI / 2.0) + ((rawAng % (Math.PI / 2.0)) / (Math.PI / 2.0) * 2.0 - 1.0) * StripSkew
                    : rawAng;
                double sc = rc.Range(PileScaleLo, PileScaleHi);
                CordDecal d;
                if (strips) d = new CordDecal(lit ? DecalKind.PowerStrip : DecalKind.PowerStripDark, at, ang, StripScale);
                else d = new CordDecal(rc.Chance(0.5) ? DecalKind.JunctionTin : DecalKind.JunctionTape, at, ang, PileJunctionScale * sc);
                var one = new List<CordDecal> { d };
                List<PilePort> mine = PortsOf(one);
                if (mine.Any(q => !w.IsWalkable(q.Tip.Floor))) continue;
                // keep boxes apart: a box whose centre lands within 0.45 of another reads as a stack, not a scatter
                if (cons.Any(o => V2.Dist(o.Pos, at) < 0.45)) continue;
                // GSS pre-release A2: never more ports than MaxPileCables cables can fill (two ports each), so a big pile
                // has no idle junction boxes; the first connectors always stand (a small pile is unchanged)
                if (cons.Count >= 2 && portsSoFar + mine.Count > 2 * MaxPileCables + (strips ? incoming : 0)) break;
                portsSoFar += mine.Count;
                cons.Add(d);
            }
            return cons;
        }


        /// <summary>Distinct strip-pile sockets for incoming graph ends, in stable order.
        /// Each end takes its nearest available port; internal heap cables reserve these ports.</summary>
        private static Dictionary<(CordEdge Edge, bool AtA), int> PileSockets(CordGraph g, VId v, List<PilePort> ports)
        {
            var slots = new Dictionary<(CordEdge Edge, bool AtA), int>();
            var used = new HashSet<int>();
            var incomingCapacity = ports.GroupBy(p => p.Connector)
                .ToDictionary(group => group.Key, group => Math.Max(0, group.Count() - 2));
            foreach (var end in IncidentEnds(g, v))
            {
                V2 from = end.AtA ? end.Edge.PA : end.Edge.PB;
                int socket = -1;
                double nearest = double.MaxValue;
                for (int k = 0; k < ports.Count; k++)
                {
                    if (used.Contains(k) || incomingCapacity[ports[k].Connector] == 0) continue;
                    double d = V2.Dist(ports[k].Tip + ports[k].Out * 0.22, from);
                    if (d < nearest) { nearest = d; socket = k; }
                }
                if (socket < 0)
                {
                    // more ends than free sockets (a small heap's cells or the port cap left too few strips): the end shares the
                    // nearest socket rather than throwing out of the Build (Codex review 2026-11-09)
                    for (int k = 0; k < ports.Count; k++)
                    {
                        double d = V2.Dist(ports[k].Tip + ports[k].Out * 0.22, from);
                        if (d < nearest) { nearest = d; socket = k; }
                    }
                    if (socket < 0) continue;   // no port at all: callers draw no strip entry (TanglePiece reserves nothing)
                    slots[(end.Edge, end.AtA)] = socket;
                    continue;
                }
                used.Add(socket);
                incomingCapacity[ports[socket].Connector]--;
                slots[(end.Edge, end.AtA)] = socket;
            }
            return slots;
        }

        /// <summary>The pile port a cord ENTERING the pile plugs into (round 5, station 1: "the cable entering the mass does not
        /// join with the rest"): the port whose lead-out point (tip + out x 0.22) is nearest the cord's arrival point.</summary>
        internal static PilePort EntryPort(List<PilePort> ports, V2 from)
        {
            PilePort best = ports[0];
            double bd = double.MaxValue;
            foreach (PilePort q in ports)
            {
                double d = V2.Dist(q.Tip + q.Out * 0.22, from);
                if (d < bd) { bd = d; best = q; }
            }
            return best;
        }

        /// <summary>
        /// A strip pile's cable from port <paramref name="pa"/> to <paramref name="pb"/> as a swirled cord: out of the socket, then its heading bends by
        /// curvature waves tight enough to curl (a third to two thirds of a cell across) and drifts toward the far socket, held home over its last third,
        /// 2.2-3x the distance between them; the whole is turned and scaled about its start to end exactly at the far socket's lead. Every point stays
        /// on the heap's own walkable cells. Null when ten draws all leave the heap: the caller keeps its spline.
        /// </summary>
        private static List<V2> Swirl(CordWorld w, HashSet<Cell> comp, PilePort pa, PilePort pb, CordRng r)
        {
            V2 s = pa.Tip + pa.Out * 0.22, e = pb.Tip + pb.Out * 0.22;
            double dist = V2.Dist(s, e);
            if (dist < 0.3) return null;
            const double ds = 0.05;
            double baseA = Math.Atan2(e.Z - s.Z, e.X - s.X);
            for (int attempt = 0; attempt < 10; attempt++)
            {
                double A = r.Range(1.6, 2.6) * r.Sign(), l1 = r.Range(1.4, 2.4), l2 = r.Range(2.8, 4.6), p1 = r.Range(0, 6.283), p2 = r.Range(0, 6.283);
                double want = Math.Max(dist * r.Range(2.2, 3.0), dist + 2.5);
                double h = Math.Atan2(pa.Out.Z, pa.Out.X), x = s.X, z = s.Z, L = 0;
                var pts = new List<V2> { s };
                while (L < want)
                {
                    double u = L / want, err = Math.Atan2(e.Z - z, e.X - x) - h;
                    while (err > Math.PI) err -= 2 * Math.PI;
                    while (err < -Math.PI) err += 2 * Math.PI;
                    double home = u < 0.65 ? 0.25 : 0.25 + 9 * (u - 0.65);
                    h += (A * (0.65 * Math.Sin(6.283 * L / l1 + p1) + 0.35 * Math.Sin(6.283 * L / l2 + p2)) * (1 - 0.7 * Math.Max(0, u - 0.65) / 0.35) + home * err) * ds;
                    x += ds * Math.Cos(h); z += ds * Math.Sin(h); L += ds;
                    pts.Add(new V2(x, z));
                }
                double ex = x - s.X, ez = z - s.Z, el = Math.Sqrt(ex * ex + ez * ez);
                if (el < 1e-6) continue;
                double sc = dist / el;
                if (sc < 0.7 || sc > 1.45) continue;
                double rot = baseA - Math.Atan2(ez, ex), c = Math.Cos(rot), sn = Math.Sin(rot);
                var o = new List<V2>(pts.Count + 2) { pa.Tip };
                bool ok = true;
                for (int i = 0; i < pts.Count && ok; i++)
                {
                    double px = pts[i].X - s.X, pz = pts[i].Z - s.Z;
                    V2 q = i == pts.Count - 1 ? e : new V2(s.X + sc * (px * c - pz * sn), s.Z + sc * (px * sn + pz * c));
                    ok = comp.Contains(q.Floor) && w.IsWalkable(q.Floor);
                    o.Add(q);
                }
                if (!ok) continue;
                o.Add(pb.Tip);
                return Geo.Resample(o, 0.05);
            }
            return null;
        }

        /// <summary>The tightest a heap's cable turns outside a whole coil (cells). Over one cell of cord it then turns at most 80 degrees, never the sharp bend never_taut_straight_cord
        /// counts; a spline through random points in the heap folded back on itself wherever two came one behind the other (pass 17: every fold of the self-test's 123 strands was a heap's).</summary>
        public const double HeapTurnR = 0.72;
        /// <summary>A heap cable's coils: whole loops, one way round, this wide (cells). The north star's own loops; a cable crammed in a heap coils, it does not fold.</summary>
        public const double HeapCoilLo = 0.48, HeapCoilHi = 0.62;
        /// <summary>How far a heap reaches from each of its conduit cells' middles (cells), drawn per cell: their union is a lumpy round outline, not the block's square.</summary>
        public const double HeapReachLo = 0.95, HeapReachHi = 1.4;
        /// <summary>The disc round a heap port's lead that counts as the heap's own ground (radius, cells): room for a cable to come out of an outward arm and round.</summary>
        public const double PortBulge = 0.8;
        /// <summary>Heap cables laid by the old spline because no walk came round on the heap's ground (the self-test reads it).</summary>
        internal static int HeapWalkMisses, HeapWalkOff, HeapWalkLong;
        /// <summary>Self-test hook: each walk attempt's points, its stops, whether it came round, and the heap's ground test.</summary>
        internal static Action<List<V2>, List<V2>, bool, Func<V2, bool>> HeapWalkTrace;
        internal static Action<string> HeapWalkWhy;

        /// <summary>Where a heap's cable may lie: on the heap's ground cells (<see cref="PileGround"/>) and within its own reach of one of its conduit cells, or round a port's lead.
        /// Sampled once on a 0.1-cell grid over the heap's box: the walk asks it a few hundred times a step.</summary>
        internal static Func<V2, bool> HeapGround(HashSet<Cell> ground, List<Cell> comp, ulong seed, List<PilePort> ports)
        {
            var reach = new Dictionary<Cell, double>();
            foreach (Cell c in comp) reach[c] = CordRng.Of(seed, "heapreach", c.X, c.Z).Range(HeapReachLo, HeapReachHi);
            // round every port's lead too: a box at the heap's edge with an arm pointing out sends its cable out and round, a bulge, where it could not turn back inside
            var bulge = ports.Select(q => q.Tip + q.Out * (0.22 + PortBulge)).ToList();
            bool At(V2 q)
            {
                if (!ground.Contains(q.Floor)) return false;
                foreach (V2 b in bulge) if (V2.Dist(q, b) <= PortBulge + 0.05) return true;
                int fx = (int)Math.Floor(q.X), fz = (int)Math.Floor(q.Z);
                for (int dx = -2; dx <= 2; dx++)
                    for (int dz = -2; dz <= 2; dz++)
                        if (reach.TryGetValue(new Cell(fx + dx, fz + dz), out double rr) && V2.Dist(q, new Cell(fx + dx, fz + dz).Centre) <= rr) return true;
                return false;
            }
            const int per = 10;   // grid steps a cell
            int x0 = ground.Min(c => c.X), z0 = ground.Min(c => c.Z), nx = (ground.Max(c => c.X) - x0 + 1) * per, nz = (ground.Max(c => c.Z) - z0 + 1) * per;
            var grid = new bool[nx * nz];
            for (int i = 0; i < nx; i++)
                for (int j = 0; j < nz; j++) grid[i * nz + j] = At(new V2(x0 + (i + 0.5) / per, z0 + (j + 0.5) / per));
            return q =>
            {
                int i = (int)Math.Floor((q.X - x0) * per), j = (int)Math.Floor((q.Z - z0) * per);
                return i >= 0 && j >= 0 && i < nx && j < nz && grid[i * nz + j];
            };
        }

        private static double Wrap(double a)
        {
            while (a > Math.PI) a -= 2 * Math.PI;
            while (a < -Math.PI) a += 2 * Math.PI;
            return a;
        }

        /// <summary>The tightest a heap cable turns right out of its plug (cells), over at most <see cref="HeapPlugReach"/> of cord: a socket's forced bend.</summary>
        private const double HeapPlugR = 0.3, HeapPlugReach = 0.45;

        /// <summary>Whether a heap cable can turn here: the heap's ground all round within 0.4 cell.</summary>
        private static bool HeapRoomy(Func<V2, bool> onGround, V2 q)
        {
            if (!onGround(q)) return false;
            for (int a = 0; a < 8; a++) if (!onGround(q + CordAudit.Dir(a * Math.PI / 4) * 0.4)) return false;
            return true;
        }

        /// <summary>The arc points from a pose turning at curvature <paramref name="k"/> for <paramref name="len"/> cells (the start left out); the end pose out.</summary>
        private static List<V2> Arc(V2 a, double h, double k, double len, out V2 end, out double hEnd)
        {
            var o = new List<V2>();
            int m = Math.Max(1, (int)Math.Ceiling(len / 0.05));
            double ds = len / m, x = a.X, z = a.Z;
            for (int i = 0; i < m; i++)
            {
                double hm = h + k * ds / 2;
                x += Math.Cos(hm) * ds; z += Math.Sin(hm) * ds;
                h += k * ds;
                o.Add(new V2(x, z));
            }
            end = new V2(x, z); hEnd = h;
            return o;
        }

        /// <summary>How a heap cable leaves its plug: straight on, or an arc at <see cref="HeapTurnR"/> or wider, to the first roomy spot; only where none stays on the heap, an arc as tight
        /// as <see cref="HeapPlugR"/> over at most <see cref="HeapPlugReach"/> cell (the plug's own forced bend: a box at the heap's edge with an arm pointing out or into a pocket). Null if
        /// nothing gets out.</summary>
        /// <paramref name="noHook"/> (a redrawn cable whose first walk hooked, <see cref="HeapRedraws"/>): every gentle way is tried before a tight plug bend, the gentle ways to
        /// anywhere roomy too, then a coil out of the plug (<see cref="HeapEscapeCoilR"/>, 330 to 570 degrees one way, past the bar's own 300-degree loop, CordShapeAudit.Bend.IsLoop, with room for its joins); the plug bend
        /// is left last. Blind cycle 1, 21 hooks at a port over 2000 seeded scenes: a bounded search over the heap's own ground found a gentle way out for 7 and a coil for the other 14.
        private static List<V2> HeapEscape(Func<V2, bool> onGround, V2 mid, V2 a, double h, CordRng r, out V2 end, out double hEnd, bool noHook = false)
        {
            // out where it can go on: roomy, headed back into the heap (toward its middle), clear ground a cell on
            bool Out(V2 e, double he) => HeapRoomy(onGround, e) && Math.Abs(Wrap(Math.Atan2(mid.Z - e.Z, mid.X - e.X) - he)) < 1.3
                                         && onGround(e + CordAudit.Dir(he) * 0.5) && onGround(e + CordAudit.Dir(he) * 1.0);
            end = a; hEnd = h;
            double kMax = 1 / HeapTurnR, kPlug = 1 / HeapPlugR;
            int sg = r.Sign();
            var tries = new List<(double k, double maxLen)> { (0, 1.2), (sg * kMax / 2, 1.6), (-sg * kMax / 2, 1.6), (sg * kMax, 2.2), (-sg * kMax, 2.2) };
            // a retry escapes another way: the gentle tries in a drawn order
            for (int i = tries.Count - 1; i > 0; i--) { int j = r.Int(0, i); var t = tries[i]; tries[i] = tries[j]; tries[j] = t; }
            var plug = new List<(double k, double maxLen)>();
            foreach (double kp in new[] { 1 / 0.5, kPlug }) { plug.Add((sg * kp, HeapPlugReach)); plug.Add((-sg * kp, HeapPlugReach)); }
            if (!noHook) tries.AddRange(plug);
            if (!noHook) return EscapeBy(tries, 0, 2, out end, out hEnd);
            // a redrawn cable: gentle and out where it can go on, else a coil to there, else a coil or a gentle way to anywhere roomy; the plug bend last
            return EscapeBy(tries, 0, 1, out end, out hEnd) ?? CoilOut(0, out end, out hEnd) ?? CoilOut(1, out end, out hEnd)
                   ?? EscapeBy(tries, 1, 2, out end, out hEnd) ?? EscapeBy(plug, 0, 2, out end, out hEnd);

            List<V2> CoilOut(int pass, out V2 cEnd, out double cH)
            {
                cEnd = a; cH = h;
                foreach (double R in HeapEscapeCoilR)
                    foreach (int s in new[] { sg, -sg })
                        for (double deg = 330; deg <= 570 + 1e-9; deg += 15)
                        {
                            List<V2> coil = Arc(a, h, s / R, deg * Math.PI / 180 * R, out V2 e, out double he);
                            if (!coil.All(onGround)) break;
                            foreach (double k2 in new[] { s * kMax, 0, -s * kMax })
                                for (double l2 = 0.3; l2 <= 1.6 + 1e-9; l2 += 0.1)
                                {
                                    List<V2> on = Arc(e, he, k2, l2, out V2 e2, out double he2);
                                    if (!on.All(onGround)) break;
                                    if (pass == 0 ? Out(e2, he2) : HeapRoomy(onGround, e2)) { coil.AddRange(on); cEnd = e2; cH = he2; return coil; }
                                }
                        }
                return null;
            }

            List<V2> EscapeBy(List<(double k, double maxLen)> ways, int pass0, int pass1, out V2 wEnd, out double wH)
            {
                wEnd = a; wH = h;
                // first out where it can go on; where no way gets there, out anywhere roomy
                for (int pass = pass0; pass < pass1; pass++)
                    foreach (var (k, maxLen) in ways)
                        for (double len = 0.2; len <= maxLen + 1e-9; len += 0.1)
                        {
                            List<V2> arc = Arc(a, h, k, len, out V2 e, out double he);
                            if (!arc.All(onGround)) break;
                            if (Math.Abs(k) > kMax)
                            {
                                // a tight plug bend, then on at the cord's own radius, either way round, to where it can go on
                                foreach (double k2 in new[] { Math.Sign(k) * kMax, 0, -Math.Sign(k) * kMax })
                                    for (double l2 = 0.3; l2 <= 1.6 + 1e-9; l2 += 0.1)
                                    {
                                        List<V2> on = Arc(e, he, k2, l2, out V2 e2, out double he2);
                                        if (!on.All(onGround)) break;
                                        if (pass == 0 ? Out(e2, he2) : HeapRoomy(onGround, e2)) { arc.AddRange(on); wEnd = e2; wH = he2; return arc; }
                                    }
                                continue;
                            }
                            if (pass == 0 ? Out(e, he) : HeapRoomy(onGround, e) && onGround(e + CordAudit.Dir(he) * 0.5)) { wEnd = e; wH = he; return arc; }
                        }
                return null;
            }
        }

        /// <summary>A Dubins path between two poses on the heap at a radius from <see cref="HeapTurnR"/> up (the order drawn), no more than one and a half turns, its straight part
        /// bowed (<see cref="Bowed"/>: a heap of straight strokes was the blind judge's "scribble of straight strokes inside a square"); null if none stays on.</summary>
        private static List<V2> HeapLeg(Func<V2, bool> onGround, V2 a, double ha, V2 b, double hb, CordRng r)
        {
            var radii = new List<double> { HeapTurnR, 0.85, 1.0, 1.25 };
            for (int i = radii.Count - 1; i > 0; i--) { int j = r.Int(0, i); double t = radii[i]; radii[i] = radii[j]; radii[j] = t; }
            int sg = r.Sign();
            double amp = r.Range(0.15, 0.28);
            foreach (double rr in radii)
                foreach (CordShape.Dubins.Path dp in CordShape.Dubins.All(a, ha, b, hb, rr).OrderBy(d => d.Len))
                {
                    if (dp.Turning > 1.5 * Math.PI) continue;
                    if (dp.Word >= 4)
                    {
                        List<V2> pts = CordShape.Dubins.Sample(a, ha, dp, 0.05);
                        if (pts.All(onGround)) return pts;
                        continue;
                    }
                    // LSL, LSR, RSL, RSR: an arc, a straight, an arc
                    double k1 = (dp.Word <= 1 ? 1 : -1) / rr, k3 = (dp.Word == 0 || dp.Word == 2 ? 1 : -1) / rr;
                    var o = new List<V2>();
                    V2 a1 = a;
                    double h1 = ha;
                    if (dp.T * rr > 1e-6) o.AddRange(Arc(a, ha, k1, dp.T * rr, out a1, out h1));
                    double ls = dp.P * rr;
                    List<V2> mid = null;
                    foreach (int side in new[] { sg, -sg, 0 })
                    {
                        mid = Bowed(a1, h1, ls, side * amp);
                        if (mid.All(onGround)) break;
                        mid = null;
                    }
                    if (mid == null) continue;
                    o.AddRange(mid);
                    V2 sEnd = a1 + CordAudit.Dir(h1) * ls;
                    if (dp.Q * rr > 1e-6) o.AddRange(Arc(sEnd, h1, k3, dp.Q * rr, out _, out _));
                    if (o.All(onGround)) return o;
                }
            return null;
        }

        /// <summary>A straight from a pose bowed off its line in one lazy wave per <see cref="BowWave"/> cells (offset sin^3: flat and unbent at both ends, so it meets the arcs either
        /// side of it without a corner or a tighter turn), at most <paramref name="amp"/> cells (sign = side) and never bending tighter than a <see cref="BowMinR"/>-cell radius, so a short
        /// straight stays nearly straight. The start left out; its end is the straight's own end.</summary>
        private static List<V2> Bowed(V2 a, double h, double len, double amp)
        {
            var o = new List<V2>();
            if (len < 1e-6) return o;
            int m = Math.Max(1, (int)Math.Ceiling(len / 0.05)), n = Math.Max(1, (int)Math.Round(len / BowWave));
            double wave = len / n, cap = wave * wave / (2.1 * Math.PI * Math.PI * BowMinR);   // |offset''| <= ~2.1 pi^2 amp / wave^2
            amp = Math.Sign(amp) * Math.Min(Math.Abs(amp), cap);
            V2 d = CordAudit.Dir(h), nn = d.Perp;
            for (int i = 1; i <= m; i++)
            {
                double t = i / (double)m, sn = Math.Sin(n * Math.PI * t);
                o.Add(a + d * (len * t) + nn * (amp * sn * sn * sn));
            }
            return o;
        }
        private const double BowWave = 2.2, BowMinR = 2.0;

        /// <summary>
        /// A heap's cable from port <paramref name="pa"/> to <paramref name="pb"/>, laid like a cord pushed into a pile: out of each plug (<see cref="HeapEscape"/>), then from stop to
        /// stop of <paramref name="stops"/> (the roomy ones) along Dubins paths at <see cref="HeapTurnR"/> or wider, each stop crossed at a heading drawn round the way on, now and then a
        /// whole coil where one fits. It never turns tighter than that radius outside a coil or its plugs' own bends, so it never folds (never_taut_straight_cord). Null when no draw stays on the heap.
        /// </summary>
        private static List<V2> HeapWalk(Func<V2, bool> onGround, V2 mid, List<V2> stops, PilePort pa, PilePort pb, CordRng r, bool noHook = false)
        {
            const double lead = 0.22;
            var via = stops.Where(q => HeapRoomy(onGround, q)).ToList();
            V2 sb = pb.Tip + pb.Out * lead;
            for (int attempt = 0; attempt < 6; attempt++)
            {
                var all = new List<V2> { pa.Tip };
                for (int q = 1; q <= 4; q++) all.Add(pa.Tip + pa.Out * (lead * q / 4));
                List<V2> ea = HeapEscape(onGround, mid, all[all.Count - 1], Math.Atan2(pa.Out.Z, pa.Out.X), r, out V2 a, out double ha, noHook);
                List<V2> eb = HeapEscape(onGround, mid, sb, Math.Atan2(pb.Out.Z, pb.Out.X), r, out V2 b, out double hb, noHook);
                if (ea == null || eb == null) { HeapWalkWhy?.Invoke("no escape " + (ea == null ? "A" : "B")); return null; }
                all.AddRange(ea);
                int coils = r.Int(0, 2);
                List<V2> last = null;
                for (int i = 0; i < via.Count && last == null; i++)
                {
                    V2 to = via[i];
                    bool final = i == via.Count - 1;
                    List<V2> leg = null;
                    double hTo = 0;
                    for (int t = 0; t < (final ? 16 : 8); t++)
                    {
                        V2 next = i + 1 < via.Count ? via[i + 1] : b;
                        hTo = Math.Atan2(next.Z - to.Z, next.X - to.X) + (final ? (t / 16.0 - 0.5) * 2 * Math.PI * 0.9 : r.Range(-1.3, 1.3));
                        leg = HeapLeg(onGround, a, ha, to, hTo, r);
                        // the last stop's heading must also let the cord come round to the far plug's way out
                        if (leg != null && final && (last = HeapLeg(onGround, to, hTo, b, hb + Math.PI, r)) == null) leg = null;
                        if (leg != null) break;
                    }
                    if (leg == null) continue;   // a stop it cannot come by is let go
                    all.AddRange(leg);
                    a = to; ha = hTo;
                    if (!final && coils > 0 && r.Chance(0.6))
                    {
                        // a whole coil where it fits
                        int sg = r.Sign();
                        double rc = r.Range(HeapCoilLo, HeapCoilHi);
                        V2 cc = a + CordAudit.Dir(ha + sg * Math.PI / 2) * rc;
                        List<V2> coil = Arc(a, ha, sg / rc, 2 * Math.PI * rc, out V2 ce, out double ch);
                        if (coil.All(q => onGround(q) && onGround(q + (q - cc).Norm() * 0.06))) { all.AddRange(coil); coils--; }
                    }
                }
                last ??= HeapLeg(onGround, a, ha, b, hb + Math.PI, r);
                HeapWalkTrace?.Invoke(all, via, last != null, onGround);
                if (last == null) { System.Threading.Interlocked.Increment(ref HeapWalkLong); HeapWalkWhy?.Invoke("last leg"); continue; }
                all.AddRange(last);
                eb.Reverse();
                all.AddRange(eb.Skip(1));
                all.Add(sb);
                for (int q = 3; q >= 0; q--) all.Add(pb.Tip + pb.Out * (lead * q / 4));
                return Geo.Resample(all, 0.05);
            }
            return null;
        }

        /// <summary>The run at each end of a heap cable <see cref="CordShape.Unkink"/> leaves as laid: the plug's tip in its socket, cells.</summary>
        private const double HeapUnkinkKeep = 0.04;

        /// <summary>How far past the middle of its cell a heap's cable may wander, as a multiple of the old 0.3 cell (so up to 0.6 past the middle).</summary>
        public const double PileSpill = 2.0;

        /// <summary>The ground a heap's cables may lie on: its own conduit cells and the open floor a cell round them (8-way), never a door, wall,
        /// furniture, another conduit or pipe, or a machine.</summary>
        internal static HashSet<Cell> PileGround(CordWorld w, List<Cell> comp)
        {
            var g = new HashSet<Cell>(comp);
            foreach (Cell c in comp)
                for (int dx = -1; dx <= 1; dx++)
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        var q = new Cell(c.X + dx, c.Z + dz);
                        if (g.Contains(q) || !w.IsWalkable(q) || w.IsDoor(q) || w.IsFurniture(q) || w.IsBusy(q) || w.IsConduit(q)) continue;
                        if (w.Machines.Any(m => m.Contains(q))) continue;
                        g.Add(q);
                    }
            return g;
        }

        /// <summary>
        /// A pile (owner review 2026-10-04 B2/B13): a mass of cables PLUGGED INTO each other. Every cable of the heap
        /// starts and ends on a connector's port, so no connector lies unused and no cable end lies loose. Star Wars,
        /// Jawa and Cybertek piles use many + and T junction boxes (the praised T junction art); the modern
        /// extension-cord pile uses power strips with a plug in their sockets.
        /// </summary>
        private static LaidPiece TanglePiece(CordWorld w, CordGraph g, VId v, CordNode nd, BuildOptions opt, Func<Cell, bool> isLive)
        {
            var p = new LaidPiece { Key = "tangle:" + nd.Cell, Owner = nd.Cell };
            List<Cell> comp = nd.Cells;
            bool lit = isLive(nd.Cell);
            p.LiveKeys.Add(nd.Cell);
            bool strips = opt.PileFor(nd.Cell) == PileArt.Strips;
            List<CordDecal> cons = PileConnectors(w, nd, opt, lit, IncidentEnds(g, v).Count);
            List<PilePort> ports = PortsOf(cons);
            if (strips)
            {
                var reserved = new HashSet<int>(PileSockets(g, v, ports).Values);
                ports = ports.Where((port, k) => !reserved.Contains(k)).ToList();
            }
            // a strip's own lead is a port too, and the first to be filled: every strip in a heap is plugged into another by its lead (the lead
            // was no port at all, and a heap's strips lay with bare leads: 3 on the owner's review map, in-game visit 1). The leads follow the
            // sockets in the list; a lead takes no plug
            int sockets = ports.Count;
            if (strips) ports.AddRange(LeadsOf(cons));
            // ---- cables: each runs port to port; cable i pairs port i with the port half the list away (another connector),
            // so the first ports/2 cables already fill every port: no socket or arm is left empty
            // HeapDensity thins a big heap; a small one keeps the old count up to HeapMinCables, so it is still a rats-nest and not a few loose cords (review 1, B2)
            int old = Math.Min(14, 4 + comp.Count / 3);
            int n = Math.Min(MaxPileCables, Math.Max(Math.Max(Math.Min(old, HeapMinCables), (int)(old * HeapDensity)), (ports.Count + 1) / 2));
            // A strip socket takes one cable end. An odd spare socket stays empty.
            if (strips) n = Math.Max(Math.Min(n, sockets / 2), Math.Min(cons.Count, sockets));
            var used = new HashSet<int>();
            var internalEnds = new int[cons.Count];
            // the heap may spill a cell past its conduit onto open floor: kept to the conduit's own cells, its cables drew the block's square
            // outline with straight sides (blind judge p14a/p15a, every look: "squared heaps with straight strokes")
            HashSet<Cell> compSet = PileGround(w, comp);
            Func<V2, bool> onGround = null;
            V2 mid = new V2(comp.Average(c => c.X + 0.5), comp.Average(c => c.Z + 0.5));
            int attempts = strips ? n * SlackRetries : n;
            for (int i = 0; i < attempts && p.Strands.Count < n && ports.Count >= 2; i++)
            {
                CordRng r = CordRng.Of(opt.Seed, "tangle", nd.Cell.X, nd.Cell.Z, i);
                int a = i % ports.Count, b = (i + ports.Count / 2) % ports.Count;
                for (int k = 0; k < ports.Count && cons.Count > 1 && ports[b].Connector == ports[a].Connector; k++) b = (b + 1) % ports.Count;
                if (strips)
                {
                    a = -1;
                    int rotation = i / Math.Max(1, n);
                    // Cover every strip before filling extra sockets. Rotate tied choices
                    // on retries so an unusable port does not starve the entire pile.
                    // a lead not yet plugged in comes first
                    for (int k = sockets; k < ports.Count && a < 0; k++) if (!used.Contains(k)) a = k;
                    bool leadFirst = a >= 0;
                    for (int k = 0; k < sockets && !leadFirst; k++)
                    {
                        int candidate = (k + rotation) % sockets;
                        if (used.Contains(candidate)) continue;
                        if (a < 0 || internalEnds[ports[candidate].Connector] < internalEnds[ports[a].Connector])
                            a = candidate;
                    }
                    if (a < 0) break;
                    b = -1;
                    // Prefer another strip, giving its least-connected connector priority.
                    for (int pass = 0; pass < 2 && b < 0; pass++)
                        for (int k = 0; k < sockets; k++)
                        {
                            int candidate = (a + sockets / 2 + k + rotation) % sockets;
                            if (candidate == a || used.Contains(candidate)
                                || (pass == 0 && ports[candidate].Connector == ports[a].Connector)) continue;
                            if (b < 0 || internalEnds[ports[candidate].Connector] < internalEnds[ports[b].Connector])
                                b = candidate;
                        }
                    if (b < 0) break;
                }
                if (a == b) continue;
                PilePort pa = ports[a], pb = ports[b];
                if (opt.Lay.FairBends)
                {
                    // a cable pushed into the pile: it wanders and coils, never folds (never_taut_straight_cord), over a lumpy round heap (not the block's square)
                    if (onGround == null)
                    {
                        // the walk may also cross the first cell of a conduit run leaving the heap: a port facing it bends its cable away there, as the run's own cord leaves
                        var walkCells = new HashSet<Cell>(compSet);
                        foreach (Cell c in comp)
                            for (int dx = -1; dx <= 1; dx++)
                                for (int dz = -1; dz <= 1; dz++)
                                {
                                    var q = new Cell(c.X + dx, c.Z + dz);
                                    if (w.IsConduit(q) && w.IsWalkable(q) && !w.IsDoor(q) && !w.IsFurniture(q) && !w.Machines.Any(m => m.Contains(q))) walkCells.Add(q);
                                }
                        onGround = HeapGround(walkCells, comp, opt.Seed, ports);
                    }
                    // a walk that hooks where nothing forces it (CordShapeAudit.Why: 28 of the 115 unforced bends over 2000 seeded scenes, blind cycle 1, most at a port) is
                    // walked again from a fresh stream, up to HeapRedraws times, the walk with the fewest kept (the first on a tie: a clean cable is unchanged); a heap of
                    // boxes' later redraws take the next port for the far end, then for the near end, instead (a port whose own ground leaves no gentle way or coil back into the heap: 8 ports, ibid.)
                    List<V2> walk = null;
                    double walkS0 = 0;
                    int walkBad = int.MaxValue, walkA = a, walkB = b, q3 = HeapRedraws / 3;
                    for (int d = 0; d <= HeapRedraws && walkBad > 0; d++)
                    {
                        int ad = a, bd = b;
                        if (!strips && d > q3)
                        {
                            if (d <= 2 * q3) bd = (b + d - q3) % ports.Count;
                            else ad = (a + d - 2 * q3) % ports.Count;
                            if (ad == bd || (cons.Count > 1 && ports[bd].Connector == ports[ad].Connector)) continue;
                        }
                        CordRng rw = d == 0 ? CordRng.Of(opt.Seed, "heapwalk", nd.Cell.X, nd.Cell.Z, i) : CordRng.Of(opt.Seed, "heapwalk", nd.Cell.X, nd.Cell.Z, i, "redraw", d);
                        var via = new List<V2>();
                        int nv = rw.Int(3, 5);
                        for (int k = 0; k < nv; k++)
                            for (int t = 0; t < 8; t++)
                            {
                                V2 q = comp[rw.Int(0, comp.Count - 1)].Centre + CordAudit.Dir(rw.Range(0, 2 * Math.PI)) * rw.Range(0, 1.1);
                                if (onGround(q)) { via.Add(q); break; }
                            }
                        List<V2> wk = HeapWalk(onGround, mid, via, ports[ad], ports[bd], rw, noHook: d > 0);
                        if (wk == null) { if (d == 0) break; continue; }
                        int bad = CordShapeAudit.Unforced(w, p.EndA, p.EndB, wk);
                        if (bad < walkBad) { walk = wk; walkBad = bad; walkS0 = rw.Value(); walkA = ad; walkB = bd; }
                    }
                    if (walk != null)
                    {
                        a = walkA; b = walkB;
                        pa = ports[a]; pb = ports[b];
                        p.Strands.Add(new CordStrand { Pts = walk, S0 = walkS0, Lay = "tangle" });
                        used.Add(a); used.Add(b);
                        internalEnds[pa.Connector]++; internalEnds[pb.Connector]++;
                        continue;
                    }
                    System.Threading.Interlocked.Increment(ref HeapWalkMisses);
                }
                // the spline cable too: one the bar counts a bend on is drawn again from a fresh stream (HeapRedraws), the draw with the fewest kept, on the heap's ground
                List<V2> P = null;
                double s0 = 0;
                int fBad = int.MaxValue, fKinks = int.MaxValue;
                for (int d = 0; d <= (opt.Lay.FairBends ? HeapRedraws : 0) && (fBad > 0 || fKinks > 0); d++)
                {
                    if (d > 0) r = CordRng.Of(opt.Seed, "tangle", nd.Cell.X, nd.Cell.Z, i, "redraw", d);
                    var stops = new List<V2> { pa.Tip, pa.Tip + pa.Out * 0.22 };
                    int ns = r.Int(2, 4);
                    for (int k = 0; k < ns; k++)
                        stops.Add(comp[r.Int(0, comp.Count - 1)].Centre + new V2(r.Range(-0.3, 0.3), r.Range(-0.3, 0.3)) * PileSpill);
                    stops.Add(pb.Tip + pb.Out * 0.22);
                    stops.Add(pb.Tip);
                    List<V2> Pd = Geo.Resample(Geo.Catmull(stops, 10), 0.05);
                    // a strip pile's cables are far apart (a strip every 7 cells), so a spline through a few cells of the heap drew
                    // long strokes corner to corner, a net (blind judge, pass 12-14): they swirl instead (owner: "a huge tangle of nasty wires and power strips all swirled together terribly")
                    List<V2> swirl = strips ? Swirl(w, compSet, pa, pb, CordRng.Of(opt.Seed, "swirl", nd.Cell.X, nd.Cell.Z, i)) : null;
                    if (swirl != null) Pd = swirl;
                    int heaps = swirl != null ? r.Int(0, 1) : r.Int(1, 2);
                    for (int k = 0; k < heaps && Pd.Count > 24; k++)
                    {
                        int j = r.Int(Pd.Count / 3, 2 * Pd.Count / 3);
                        var win = Pd.GetRange(Math.Max(0, j - 2), Math.Min(Pd.Count, j + 3) - Math.Max(0, j - 2));
                        Geo.TanNorm(win, win.Count / 2, out V2 t, out V2 nn);
                        // with FairBends a heap's spare turns are loose and broad (the owner: "what they avoid are sharp curves"), not a tight spring reversing at every turn
                        var hp = opt.Lay.FairBends ? CordLayer.LooseHeap(Pd[j], t, nn, r.Range(CordLayer.RoundLoopMinR, 0.7), r.Sign(), r) : CordLayer.Heap(Pd[j], t, nn, r.Range(0.2, 0.4), r.Sign(), r);
                        // a broad turn that would leave the heap's ground is left out, not the whole cable (a strip lost a plugged cable: B13, pile look rule 1)
                        if (opt.Lay.FairBends && !hp.All(q => compSet.Contains(q.Floor))) continue;
                        var o = new List<V2>(Pd.GetRange(0, j));
                        o.AddRange(hp);
                        o.AddRange(Pd.GetRange(j + 1, Pd.Count - j - 1));
                        Pd = o;
                    }
                    Pd = Geo.Resample(Pd, 0.05);
                    CordLayer.Smooth(w, Pd, 3);
                    Pd[0] = pa.Tip; Pd[Pd.Count - 1] = pb.Tip;
                    Pd = CordShape.Unfold(w, Pd);
                    if (opt.Lay.FairBends) Pd = CordShape.Fair(w, Pd, 0.22, 0.22, null, compSet, cutLoops: false);
                    if (!Pd.All(q => compSet.Contains(q.Floor))) { if (d == 0) break; continue; }
                    // each draw is rounded first (CordShape.Unkink, no bend added); then draws compare by the bar's bends, then by kinks left (a spline that
                    // doubles back where no rounding fits is drawn again: the one pile cable the region sweep left, 2026-11-22)
                    int kd = 0;
                    if (opt.Lay.FairBends && !UnkinkOff)
                    {
                        Func<V2, bool> heapOk = q => compSet.Contains(q.Floor) || (onGround != null && onGround(q));
                        Pd = CordShape.Unkink(Pd, heapOk, null, HeapUnkinkKeep, HeapUnkinkKeep, Q => CordShapeAudit.Unforced(w, p.EndA, p.EndB, Q));
                        kd = CordShapeAudit.Kinks(Pd).Count;
                    }
                    int bd = opt.Lay.FairBends ? CordShapeAudit.Unforced(w, p.EndA, p.EndB, Pd) : 0;
                    if (bd < fBad || (bd == fBad && kd < fKinks)) { P = Pd; fBad = bd; fKinks = kd; s0 = r.Value(); }
                }
                if (P == null) continue;
                p.Strands.Add(new CordStrand { Pts = P, S0 = s0, Lay = "tangle" });
                used.Add(a); used.Add(b);
                internalEnds[pa.Connector]++; internalEnds[pb.Connector]++;
            }
            // a heap cable's bend the bar still counts is eased in place, on the heap's ground, from its port's tip if it hooks there (blind cycle 1: 30 of the
            // 66 unforced bends left over 400 random scenes were heap cables)
            if (opt.Lay.FairBends)
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 5) continue;
                    Func<V2, bool> heap = q => compSet.Contains(q.Floor) || (onGround != null && onGround(q));
                    List<V2> eased = CordSlacken.Unbend(w, s.Pts, 0.22, 0.22, null, null, heap, s.Ties, 0, 0, !strips, !strips);
                    if (eased != null) { s.Pts = eased; s.Lay += "+unbend"; }
                }
            // a heap cable's kink where its port's lead meets the walk or spline after it is rounded on the heap's ground; its port end keeps only the plug's own tip
            // (the owner's walk of 2026-11-22, station 3: every heap kink lay on a spline cable, the fallback when no walk fits)
            if (opt.Lay.FairBends && !UnkinkOff)
                foreach (CordStrand s in p.Strands)
                {
                    if (s.Pts == null || s.Pts.Count < 6) continue;
                    Func<V2, bool> heap = q => compSet.Contains(q.Floor) || (onGround != null && onGround(q));
                    List<V2> q2 = CordShape.Unkink(s.Pts, heap, s.Ties, HeapUnkinkKeep, HeapUnkinkKeep, Q => CordShapeAudit.Unforced(w, p.EndA, p.EndB, Q));
                    if (!ReferenceEquals(q2, s.Pts)) { s.Pts = q2; s.Lay += "+unkink"; }
                }
            // a heap's box draws only the arms a cable or an arriving cord is on (the bar: no stub drawn bare while a cord is attached
            // elsewhere on its piece; PoseJunction's rule for a junction's own box). A heap's cables are capped and a walk can fail, so
            // an arm could be left over: two bare arms in one heap on the owner's review map under every junction-box look.
            if (!strips)
            {
                List<PilePort> allPorts = PortsOf(cons);
                var taken = new List<V2>();
                foreach (CordStrand s in p.Strands) if (s.Pts != null && s.Pts.Count > 1) { taken.Add(s.Pts[0]); taken.Add(s.Pts[s.Pts.Count - 1]); }
                if (allPorts.Count > 0)
                    foreach (var end in IncidentEnds(g, v)) taken.Add(EntryPort(allPorts, end.AtA ? end.Edge.PA : end.Edge.PB).Tip);
                for (int ci = 0; ci < cons.Count; ci++)
                {
                    CordDecal d = cons[ci];
                    bool tape = d.Kind == DecalKind.JunctionTape;
                    int[] bits = tape ? new[] { 1, 4, 8 } : new[] { 1, 2, 4, 8 };
                    List<PilePort> mine = PortsOf(new List<CordDecal> { d });
                    int mask = 0, all = 0;
                    for (int k = 0; k < mine.Count; k++)
                    {
                        all |= bits[k];
                        foreach (V2 t in taken) if (V2.Dist(t, mine[k].Tip) < 0.06) { mask |= bits[k]; break; }
                    }
                    if (mask == 0 || mask == all) continue;
                    // the same arms, at the same tips: the + box at the T's meeting point, cut to the arms in use
                    V2 meet = d.Pos + CordAudit.Rot(new V2(0, tape ? TapeAnchorZ * d.Scale : 0), d.Angle);
                    cons[ci] = new CordDecal(DecalKind.JunctionTin, meet, d.Angle, d.Scale) { Ports = mask };
                }
            }
            // ---- connectors are printed over the cables; a strip gets a plug in every socket a cable uses
            p.Decals.AddRange(cons);
            if (strips)
                foreach (int k in used.Where(x => x < sockets).OrderBy(x => x))
                {
                    PilePort q = ports[k];
                    p.Decals.Add(new CordDecal(DecalKind.PlugTop, q.Tip - q.Out * PlugTopReach, Math.Atan2(q.Out.Z, q.Out.X), PlugTopScale));
                }
            return p;
        }
    }
}
