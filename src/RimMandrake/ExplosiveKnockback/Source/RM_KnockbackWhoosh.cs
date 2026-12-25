using System;
using System.Collections.Generic;

namespace RimMandrake.ExplosiveKnockback
{
    // The air wave (0.4.0; owner 2026-11-26: "The 'blowback' range of setting a whole moat of chemfuel on fire should be
    // bigger than the squares of the moat itself (expanding air) ... what happens when something bigger than 1 square blows
    // up? Let's make sure it has a REALLY big range of 'whoosh' knocking things back"). Verse-free, like RM_KnockbackMath.cs:
    // Source/SelfTest compiles THIS file, so every rule here is tested as shipped.
    //
    // A source bigger than one square is a set of cells that catch together: a lit moat or spill of fuel (FlowWorks), a
    // declared flash (Ignition), several charges going off side by side. One cell alone is a plain blast and makes no wave.
    // The wave is air: it floods out from every source cell, round corners and through open doors, never through walls,
    // to a reach that grows with the square root of what burned, and pushes each thing away from the source cell nearest
    // to it by the air's own path. The push is the ordinary throw (mass, caps, walls, pits, recovery), with no damage.

    public enum KbAirCell : byte { Open = 0, Blocked = 1, Half = 2 }   // Half: an open door, air passes at double cost

    public interface IKbAir
    {
        KbAirCell Air(int x, int z);
    }

    /// <summary>What a source cell is. Liquid and Flash cells join only cells that catch in the same short window; Blast
    /// cells (one per explosion, at its centre, with its radius) also join blasts of the last BlastJoinTicks, because a
    /// chain of charges goes off wick by wick.</summary>
    public enum KbWhooshKind : byte { Liquid = 0, Gas = 1, Blast = 2, Flash = 3 }

    public struct KbWhooshCell
    {
        public int x, z, tick;
        public float charge;      // how much burned here, in "one cell of chemfuel" units
        public float radius;      // a Blast cell's own blast radius (its wave starts at that edge); 0 otherwise
        public KbWhooshKind kind;
        public bool waved;        // already part of a wave (memory only)
    }

    public sealed class KbWhooshBatch
    {
        public int id;
        public int tick;
        public List<KbWhooshCell> fresh = new List<KbWhooshCell>();   // the cells that make this wave
        public List<KbWhooshCell> body = new List<KbWhooshCell>();    // fresh + the burning cells they touch (for reading; the wave runs from the fresh cells)
        public float charge;      // Q: summed over the fresh cells (a long moat whooshes run by run, each run its own size)
        public float reach;       // cells beyond the sources
        public float force;       // the throw force at a source cell
        public float cx, cz;      // centre of the fresh cells (sound, shake)
    }

    public struct KbWhooshHit
    {
        public int x, z;
        public float dist;        // air-path distance from the nearest source (0 on a source cell)
        public int sx, sz;        // that source cell
        public int ax, az;        // the cell a few steps back along the air's path: the push runs from there (round a corner, not into the wall)
    }

    public static class KbWhoosh
    {
        /// <summary>A group closes (and waves, if big enough) once no cell has joined it for this many ticks...</summary>
        public const int QuietTicks = 6;
        /// <summary>...or once its oldest cell is this old: a long moat whooshes in runs behind its front.</summary>
        public const int MaxAgeTicks = 24;
        /// <summary>How long a burned cell is remembered as part of a body (its charge counts toward later runs).</summary>
        public const int MemoryTicks = 600;
        /// <summary>Blasts this close in time and touching are one event (vanilla wicks run 30-60 ticks).</summary>
        public const int BlastJoinTicks = 90;
        /// <summary>"Bigger than one square": fewer cells than this is a plain blast, as before 0.4.0.</summary>
        public const int MinCells = 3;
        public const float ReachPerRootCharge = 3f;   // the owner: "a REALLY big range": a 15-cell run of fuel reaches 11-12 cells
        public const float MinReach = 3f;
        public const float FrontCellsPerTick = 0.8f;
        /// <summary>A blast's charge per cell of its disc, times its throw force (a frag grenade's 11 cells = 2.8).</summary>
        public const float BlastChargePerCell = 0.25f;
        public const float MaxCharge = 400f;
        /// <summary>The push on a cell runs from the cell this many steps back along the air's path.</summary>
        public const int PushBackSteps = 3;

        public static float Reach(float charge, float reachLimit)
        {
            float r = ReachPerRootCharge * (float)Math.Sqrt(Math.Max(0f, Math.Min(charge, MaxCharge)));
            if (r < MinReach)
            {
                r = MinReach;
            }
            return reachLimit > 0f && r > reachLimit ? reachLimit : r;
        }

        /// <summary>The throw force at a source cell: 0.45 for the smallest wave, growing with the root of the charge to 1.5,
        /// times the player's strength setting. In the throw kernel force 1 is a mortar shell beside a person.</summary>
        public static float Force(float charge, float strength)
        {
            float f = 0.45f + 0.1f * (float)Math.Sqrt(Math.Max(0f, Math.Min(charge, MaxCharge)));
            if (f > 1.5f)
            {
                f = 1.5f;
            }
            return f * Math.Max(0f, strength);
        }

        public static float BlastCharge(float radius, float force)
        {
            return BlastChargePerCell * Math.Max(0f, force) * (float)(Math.PI * radius * radius);
        }

        /// <summary>The kernel reads a throw as force x (1 - straight distance / radius). The wave's falloff runs along the
        /// air's path instead, so the request carries the radius that makes the two agree: straight x reach / path.</summary>
        public static float KernelRadius(float straight, float pathDist, float reach)
        {
            if (reach <= 0f)
            {
                return 0f;
            }
            if (pathDist <= 0.001f || straight <= 0.001f)
            {
                return Math.Max(reach, straight + 0.01f) * (pathDist <= 0.001f ? 1000f : 1f);
            }
            return straight * reach / pathDist;
        }

        /// <summary>The wave's own harm to a pawn it reaches (0.4.5, the owner at the 0.4.4 walk: "some heat damage and some
        /// bruise damage and possibly knock people over briefly, though not nearly as much as if they are thrown into an
        /// object or wall"). Scale = path falloff (1 at the fire, 0 at the rim) x the wave's force up to 1 (a 40-cell moat;
        /// a 12-cell ditch is 0.8; the strength setting is inside the force). Burn = burnMax x scale and bruise = bruiseMax x
        /// scale, each dropped under 0.5 (no scratch nobody can see); the knock-down is a stun of knockTicks x (0.5 + 0.5
        /// scale), none under scale 0.1. With the defaults (3, 2, 90) the most a wave does is 5 damage and 1.5 seconds down,
        /// under one wall impact of a short throw (2 cells left x 4 = 8, and the landing stun on top).</summary>
        public static void Harm(float pathDist, float reach, float force, float burnMax, float bruiseMax, int knockTicks,
            out float burn, out float bruise, out int knock)
        {
            burn = 0f;
            bruise = 0f;
            knock = 0;
            if (!(reach > 0f) || !(force > 0f) || pathDist >= reach)
            {
                return;
            }
            float fall = 1f - Math.Max(0f, pathDist) / reach;
            float scale = fall * Math.Min(1f, force);
            float b = Math.Max(0f, burnMax) * scale, r = Math.Max(0f, bruiseMax) * scale;
            burn = b >= 0.5f ? b : 0f;
            bruise = r >= 0.5f ? r : 0f;
            knock = scale >= 0.1f && knockTicks > 0 ? (int)Math.Round(knockTicks * (0.5f + 0.5f * scale)) : 0;
        }

        public static int DelayTicks(float pathDist)
        {
            return pathDist <= 0f ? 0 : (int)(pathDist / FrontCellsPerTick);
        }

        private static bool Touch(KbWhooshCell a, KbWhooshCell b)
        {
            int dx = Math.Abs(a.x - b.x), dz = Math.Abs(a.z - b.z);
            if (a.radius <= 0f && b.radius <= 0f)
            {
                return dx <= 1 && dz <= 1;
            }
            float reach = a.radius + b.radius + 1.5f;
            return dx * dx + dz * dz <= reach * reach;
        }

        // ── the flood ────────────────────────────────────────────────────────
        /// <summary>Air-path distances from the sources, out to `reach`: 8-way steps (1 and 1.41), no step into a Blocked
        /// cell, no diagonal past a Blocked corner, double cost into a Half cell. A Blast source starts at its own edge
        /// (distance -radius, read as 0 inside its disc). Source cells themselves are returned at distance 0 even when they
        /// are Blocked for walking air (a lit channel is not a wall).</summary>
        public static List<KbWhooshHit> Flood(IKbAir air, List<KbWhooshCell> sources, float reach)
        {
            var hits = new List<KbWhooshHit>();
            if (sources == null || sources.Count == 0 || reach <= 0f)
            {
                return hits;
            }
            int minX = int.MaxValue, minZ = int.MaxValue, maxX = int.MinValue, maxZ = int.MinValue;
            float maxR = 0f;
            foreach (KbWhooshCell s in sources)
            {
                minX = Math.Min(minX, s.x); maxX = Math.Max(maxX, s.x);
                minZ = Math.Min(minZ, s.z); maxZ = Math.Max(maxZ, s.z);
                maxR = Math.Max(maxR, s.radius);
            }
            int pad = (int)Math.Ceiling(reach + maxR) + 1;
            minX -= pad; minZ -= pad; maxX += pad; maxZ += pad;
            int w = maxX - minX + 1, h = maxZ - minZ + 1;
            if ((long)w * h > 4000000L)
            {
                return hits;   // absurd extent: no wave rather than a hitch
            }
            var dist = new float[w * h];
            var src = new int[w * h];
            var done = new bool[w * h];
            var par = new int[w * h];
            for (int i = 0; i < dist.Length; i++)
            {
                dist[i] = float.MaxValue;
                src[i] = -1;
                par[i] = -1;
            }
            var heap = new MinHeap(Math.Max(64, sources.Count * 8));
            for (int k = 0; k < sources.Count; k++)
            {
                KbWhooshCell s = sources[k];
                int i = (s.z - minZ) * w + (s.x - minX);
                float d0 = -Math.Max(0f, s.radius);
                if (d0 < dist[i])
                {
                    dist[i] = d0;
                    src[i] = k;
                    heap.Push(d0, i);
                }
            }
            while (heap.Count > 0)
            {
                heap.Pop(out float d, out int i);
                if (done[i] || d > dist[i])
                {
                    continue;
                }
                done[i] = true;
                int x = i % w + minX, z = i / w + minZ;
                KbWhooshCell s = sources[src[i]];
                int a = i;
                for (int back = 0; back < PushBackSteps && par[a] >= 0; back++)
                {
                    a = par[a];
                }
                hits.Add(new KbWhooshHit { x = x, z = z, dist = d < 0f ? 0f : d, sx = s.x, sz = s.z, ax = a % w + minX, az = a / w + minZ });
                for (int n = 0; n < 8; n++)
                {
                    int nx = x + NX[n], nz = z + NZ[n];
                    if (nx < minX || nx > maxX || nz < minZ || nz > maxZ)
                    {
                        continue;
                    }
                    KbAirCell c = air.Air(nx, nz);
                    if (c == KbAirCell.Blocked)
                    {
                        continue;
                    }
                    bool diag = NX[n] != 0 && NZ[n] != 0;
                    if (diag && (air.Air(x + NX[n], z) == KbAirCell.Blocked || air.Air(x, z + NZ[n]) == KbAirCell.Blocked))
                    {
                        continue;
                    }
                    float step = (diag ? 1.41421356f : 1f) * (c == KbAirCell.Half ? 2f : 1f);
                    float nd = d + step;
                    if (nd > reach)
                    {
                        continue;
                    }
                    int ni = (nz - minZ) * w + (nx - minX);
                    if (!done[ni] && nd < dist[ni])
                    {
                        dist[ni] = nd;
                        src[ni] = src[i];
                        par[ni] = i;
                        heap.Push(nd, ni);
                    }
                }
            }
            return hits;
        }

        private static readonly int[] NX = { 1, -1, 0, 0, 1, 1, -1, -1 };
        private static readonly int[] NZ = { 0, 0, 1, -1, 1, -1, 1, -1 };

        private sealed class MinHeap
        {
            private float[] keys;
            private int[] vals;
            public int Count;

            public MinHeap(int cap)
            {
                keys = new float[cap];
                vals = new int[cap];
            }

            public void Push(float k, int v)
            {
                if (Count == keys.Length)
                {
                    Array.Resize(ref keys, Count * 2);
                    Array.Resize(ref vals, Count * 2);
                }
                int i = Count++;
                while (i > 0)
                {
                    int p = (i - 1) / 2;
                    if (keys[p] <= k)
                    {
                        break;
                    }
                    keys[i] = keys[p];
                    vals[i] = vals[p];
                    i = p;
                }
                keys[i] = k;
                vals[i] = v;
            }

            public void Pop(out float k, out int v)
            {
                k = keys[0];
                v = vals[0];
                Count--;
                if (Count == 0)
                {
                    return;
                }
                float lk = keys[Count];
                int lv = vals[Count];
                int i = 0;
                while (true)
                {
                    int c = i * 2 + 1;
                    if (c >= Count)
                    {
                        break;
                    }
                    if (c + 1 < Count && keys[c + 1] < keys[c])
                    {
                        c++;
                    }
                    if (keys[c] >= lk)
                    {
                        break;
                    }
                    keys[i] = keys[c];
                    vals[i] = vals[c];
                    i = c;
                }
                keys[i] = lk;
                vals[i] = lv;
            }
        }

        // ── which cells catch together ──────────────────────────────────────
        /// <summary>Which cells of a list touch a given cell, without comparing every pair: plain cells are found by their
        /// eight neighbours in a table, blast cells (few) are compared one by one.</summary>
        private sealed class Index
        {
            private readonly List<KbWhooshCell> cells;
            private readonly Dictionary<long, List<int>> at = new Dictionary<long, List<int>>();
            private readonly List<int> blasts = new List<int>();

            private static long Key(int x, int z) => ((long)x << 32) ^ (uint)z;

            public Index(List<KbWhooshCell> cells)
            {
                this.cells = cells;
                for (int i = 0; i < cells.Count; i++)
                {
                    if (cells[i].radius > 0f)
                    {
                        blasts.Add(i);
                        continue;
                    }
                    long k = Key(cells[i].x, cells[i].z);
                    if (!at.TryGetValue(k, out List<int> l))
                    {
                        at[k] = l = new List<int>(1);
                    }
                    l.Add(i);
                }
            }

            /// <summary>Fills `into` with the index of every cell of the list that touches c (c itself included when it is
            /// in the list).</summary>
            public void Touching(KbWhooshCell c, List<int> into)
            {
                into.Clear();
                if (c.radius > 0f)
                {
                    for (int i = 0; i < cells.Count; i++)
                    {
                        if (Touch(c, cells[i]))
                        {
                            into.Add(i);
                        }
                    }
                    return;
                }
                for (int dx = -1; dx <= 1; dx++)
                {
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        if (at.TryGetValue(Key(c.x + dx, c.z + dz), out List<int> l))
                        {
                            into.AddRange(l);
                        }
                    }
                }
                for (int k = 0; k < blasts.Count; k++)
                {
                    if (Touch(c, cells[blasts[k]]))
                    {
                        into.Add(blasts[k]);
                    }
                }
            }
        }

        /// <summary>One map's source cells. Add() as cells catch; Close(now) each tick returns the waves that are due.</summary>
        public sealed class Collector
        {
            private readonly List<KbWhooshCell> pending = new List<KbWhooshCell>();
            private readonly List<KbWhooshCell> memory = new List<KbWhooshCell>();
            private readonly HashSet<long> known = new HashSet<long>();   // liquid/gas/flash cells pending or remembered
            private int nextId;

            public int PendingCount => pending.Count;
            public int MemoryCount => memory.Count;

            private static long Key(int x, int z) => ((long)x << 32) ^ (uint)z;

            /// <summary>A cell caught. A liquid, gas or flash cell already burning (pending or remembered) is not a new
            /// cell; every blast is.</summary>
            public bool Add(int x, int z, float charge, float radius, KbWhooshKind kind, int now)
            {
                if (charge <= 0f)
                {
                    return false;
                }
                if (kind != KbWhooshKind.Blast && !known.Add(Key(x, z)))
                {
                    return false;
                }
                pending.Add(new KbWhooshCell { x = x, z = z, tick = now, charge = charge, radius = kind == KbWhooshKind.Blast ? Math.Max(0f, radius) : 0f, kind = kind });
                return true;
            }

            public void Clear()
            {
                pending.Clear();
                memory.Clear();
                known.Clear();
            }

            /// <summary>Groups the pending cells by touch, closes each group that has gone quiet or grown old, and returns a
            /// batch for each closed group that is bigger than one square. Every closed cell is then remembered.</summary>
            public List<KbWhooshBatch> Close(int now, float strength, float reachLimit)
            {
                List<KbWhooshBatch> outb = null;
                Forget(now);   // first: a cell long burned out neither joins a new wave nor blocks its square from catching again
                if (pending.Count == 0)
                {
                    return outb;
                }
                int n = pending.Count;
                var group = new int[n];
                for (int i = 0; i < n; i++)
                {
                    group[i] = -1;
                }
                var index = new Index(pending);
                var near = new List<int>();
                int groups = 0;
                var stack = new Stack<int>();
                for (int i = 0; i < n; i++)
                {
                    if (group[i] >= 0)
                    {
                        continue;
                    }
                    group[i] = groups;
                    stack.Push(i);
                    while (stack.Count > 0)
                    {
                        int a = stack.Pop();
                        index.Touching(pending[a], near);
                        for (int k = 0; k < near.Count; k++)
                        {
                            int b = near[k];
                            if (group[b] < 0)
                            {
                                group[b] = groups;
                                stack.Push(b);
                            }
                        }
                    }
                    groups++;
                }
                var closedIdx = new List<int>();
                var oldestOf = new int[groups];
                var newestOf = new int[groups];
                var members = new List<int>[groups];
                for (int g = 0; g < groups; g++)
                {
                    oldestOf[g] = int.MaxValue;
                    newestOf[g] = int.MinValue;
                }
                for (int i = 0; i < n; i++)
                {
                    int g = group[i];
                    oldestOf[g] = Math.Min(oldestOf[g], pending[i].tick);
                    newestOf[g] = Math.Max(newestOf[g], pending[i].tick);
                    (members[g] ?? (members[g] = new List<int>())).Add(i);
                }
                for (int g = 0; g < groups; g++)
                {
                    if (now - newestOf[g] < QuietTicks && now - oldestOf[g] < MaxAgeTicks)
                    {
                        continue;   // still catching
                    }
                    var fresh = new List<KbWhooshCell>(members[g].Count);
                    foreach (int i in members[g])
                    {
                        fresh.Add(pending[i]);
                        closedIdx.Add(i);
                    }
                    KbWhooshBatch batch = Judge(fresh, now, strength, reachLimit);
                    if (batch != null)
                    {
                        (outb ?? (outb = new List<KbWhooshBatch>())).Add(batch);
                    }
                }
                if (closedIdx.Count > 0)
                {
                    closedIdx.Sort();
                    for (int k = closedIdx.Count - 1; k >= 0; k--)
                    {
                        pending.RemoveAt(closedIdx[k]);
                    }
                }
                Forget(now);
                return outb;
            }

            /// <summary>One closed group: its body is the group plus every remembered cell it touches (transitively). It waves
            /// when its cells that have not waved yet (the group, and for blasts the touching blasts of the last
            /// BlastJoinTicks) number MinCells or more. Either way the group is remembered.</summary>
            private KbWhooshBatch Judge(List<KbWhooshCell> fresh, int now, float strength, float reachLimit)
            {
                var body = new List<KbWhooshCell>(fresh);
                var inBody = new bool[memory.Count];
                var index = new Index(memory);
                var near = new List<int>();
                for (int b = 0; b < body.Count; b++)
                {
                    index.Touching(body[b], near);
                    for (int k = 0; k < near.Count; k++)
                    {
                        int m = near[k];
                        if (!inBody[m])
                        {
                            inBody[m] = true;
                            body.Add(memory[m]);
                        }
                    }
                }
                int unwaved = fresh.Count;
                var late = new List<int>();
                for (int m = 0; m < memory.Count; m++)
                {
                    if (inBody[m] && !memory[m].waved && memory[m].kind == KbWhooshKind.Blast && now - memory[m].tick <= BlastJoinTicks)
                    {
                        unwaved++;
                        late.Add(m);
                    }
                }
                KbWhooshBatch batch = null;
                if (unwaved >= MinCells)
                {
                    batch = new KbWhooshBatch { id = ++nextId, tick = now, body = body };
                    batch.fresh.AddRange(fresh);
                    foreach (int m in late)
                    {
                        batch.fresh.Add(memory[m]);
                        KbWhooshCell c = memory[m];
                        c.waved = true;
                        memory[m] = c;
                    }
                    float q = 0f, sx = 0f, sz = 0f;
                    foreach (KbWhooshCell c in batch.fresh)
                    {
                        q += c.charge;
                        sx += c.x;
                        sz += c.z;
                    }
                    batch.charge = Math.Min(q, MaxCharge);
                    batch.cx = sx / batch.fresh.Count;
                    batch.cz = sz / batch.fresh.Count;
                    batch.reach = Reach(batch.charge, reachLimit);
                    batch.force = Force(batch.charge, strength);
                }
                foreach (KbWhooshCell f in fresh)
                {
                    KbWhooshCell c = f;
                    c.waved = batch != null;
                    memory.Add(c);
                }
                return batch;
            }

            private void Forget(int now)
            {
                for (int i = memory.Count - 1; i >= 0; i--)
                {
                    if (now - memory[i].tick > MemoryTicks)
                    {
                        if (memory[i].kind != KbWhooshKind.Blast)
                        {
                            known.Remove(Key(memory[i].x, memory[i].z));
                        }
                        memory.RemoveAt(i);
                    }
                }
            }
        }
    }
}
