using System;
using System.Collections.Generic;
using System.Globalization;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>How a body moves over the ground, and so what it leaves in it.</summary>
    public enum RM_GaitKind : byte
    {
        Auto = 0,       // worked out from the race's body (RM_Gait)
        Prints = 1,     // boots, paws, great feet: the ordinary footprints
        Wheels = 2,     // count parallel grooves, the outer two a gauge apart
        Ball = 3,       // one broad shallow furrow
        Treads = 4,     // two bands with cleat marks
        ManyLegs = 5,   // glides on rows of tiny legs: a shallow swath, pricked along both edges
        Slide = 6,      // a belly, a skirt, a dragged body: a smooth trough
        Hover = 7,      // touches nothing, leaves nothing
        Pits = 8,       // pointed or round leg ends: small round pits, count of them
        Plates = 9,     // two flat metal feet
        Claws = 10      // two feet of three spread toes
    }

    /// <summary>One gait with its measures, all in cells.</summary>
    public struct RM_GaitSpec : IEquatable<RM_GaitSpec>
    {
        public RM_GaitKind kind;
        public int count;       // wheels (1..3) or legs (3..8)
        public float gauge;     // between the middles of the outer grooves, bands or feet
        public float width;     // of one groove, band, trough, pit or foot
        public float length;    // of a foot, or of the stance of many legs

        public bool Equals(RM_GaitSpec o) => kind == o.kind && count == o.count && gauge == o.gauge && width == o.width && length == o.length;
        public override bool Equals(object o) => o is RM_GaitSpec && Equals((RM_GaitSpec)o);
        public override int GetHashCode() => (((int)kind * 31 + count) * 31 + gauge.GetHashCode()) * 31 + width.GetHashCode() * 7 + length.GetHashCode();

        public bool Rolls => kind >= RM_GaitKind.Wheels && kind <= RM_GaitKind.Slide;
        public bool Steps => kind >= RM_GaitKind.Pits;

        public string Key => string.Format(CultureInfo.InvariantCulture, "{0};{1};{2:0.###};{3:0.###};{4:0.###}",
            (int)kind, count, gauge, width, length);

        public static bool TryParse(string key, out RM_GaitSpec s)
        {
            s = default(RM_GaitSpec);
            string[] p = (key ?? "").Split(';');
            int k;
            if (p.Length != 5 || !int.TryParse(p[0], out k) || k < 2 || k > 10 || !int.TryParse(p[1], out s.count)) return false;
            s.kind = (RM_GaitKind)k;
            return F(p[2], out s.gauge) && F(p[3], out s.width) && F(p[4], out s.length);
        }

        private static bool F(string t, out float v)
        {
            return float.TryParse(t, NumberStyles.Float, CultureInfo.InvariantCulture, out v);
        }

        /// <summary>Fills what was left at 0 from a body <paramref name="body"/> cells wide, and holds every measure in bounds.</summary>
        public RM_GaitSpec Filled(float body)
        {
            RM_GaitSpec s = this;
            switch (kind)
            {
                case RM_GaitKind.Wheels:
                    if (s.count < 1) s.count = 2;
                    if (s.count > 3) s.count = 3;
                    if (s.width <= 0f) s.width = 0.13f * body + 0.04f;
                    if (s.gauge <= 0f) s.gauge = 0.72f * body;
                    if (s.count == 1) s.gauge = 0f;
                    break;
                case RM_GaitKind.Ball: s.count = 1; s.gauge = 0f; if (s.width <= 0f) s.width = 0.6f * body; break;
                case RM_GaitKind.Treads:
                    s.count = 2;
                    if (s.width <= 0f) s.width = 0.27f * body;
                    if (s.gauge <= 0f) s.gauge = 0.7f * body;
                    break;
                case RM_GaitKind.ManyLegs:
                case RM_GaitKind.Slide: s.count = 1; s.gauge = 0f; if (s.width <= 0f) s.width = 0.62f * body; break;
                case RM_GaitKind.Pits:
                    if (s.count < 3) s.count = 4;
                    if (s.count > 8) s.count = 8;
                    if (s.width <= 0f) s.width = 0.05f + 0.06f * body;
                    if (s.gauge <= 0f) s.gauge = 0.95f * body;
                    if (s.length <= 0f) s.length = 0.7f * body;
                    break;
                case RM_GaitKind.Plates:
                case RM_GaitKind.Claws:
                    s.count = 2;
                    if (s.width <= 0f) s.width = 0.17f * body;
                    if (s.length <= 0f) s.length = (kind == RM_GaitKind.Claws ? 0.36f : 0.30f) * body;
                    if (s.gauge <= 0f) s.gauge = 0.30f * body;
                    break;
            }
            s.width = Clamp(s.width, 0.04f, 2.4f);
            s.gauge = Clamp(s.gauge, 0f, 2.6f);
            s.length = Clamp(s.length, 0f, 2.4f);
            return s;
        }

        private static float Clamp(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
    }

    /// <summary>One mark to lay. around: it lies in the next stretch of ground, and here it only wipes what is older.</summary>
    public struct RM_RollItem
    {
        public RM_GaitSpec spec;
        public int x, z, inDir, outDir, tick;
        public bool snow, old, around;
        public float opacity;
    }

    public struct RM_RollVert
    {
        public float x, z;          // world cells
        public byte r, g, b, a;
    }

    /// <summary>One mark, worked out: its corners and its triangles.</summary>
    public sealed class RM_LaidMark
    {
        public RM_RollVert[] verts;
        public ushort[] tris;
        internal readonly HashSet<long> cut = new HashSet<long>();      // the marks that have cut into it
        internal int cutByNewer;
    }

    /// <summary>The worked-out marks of one stretch of ground between two redraws. What one redraw did not use is dropped.
    /// It belongs to one light: Clear it when the sun moves.</summary>
    public sealed class RM_RollCache
    {
        private Dictionary<long, RM_LaidMark> last = new Dictionary<long, RM_LaidMark>(), now = new Dictionary<long, RM_LaidMark>();
        public int made;            // marks worked out anew, for the readings

        internal RM_LaidMark Find(long key)
        {
            if (now.TryGetValue(key, out RM_LaidMark m)) return m;
            if (!last.TryGetValue(key, out m)) return null;
            now[key] = m;
            return m;
        }

        internal void Keep(long key, RM_LaidMark m) { now[key] = m; made++; }

        internal void Turn()
        {
            Dictionary<long, RM_LaidMark> t = last;
            last = now;
            now = t;
            now.Clear();
        }

        public void Clear() { last.Clear(); now.Clear(); }
    }

    // ════════════════════════════════════════════════════════════════════
    // The shape and the light of a wheel track, a tread, a trough or a metal foot. System-only: the offline
    // self test and the offline pictures compile this file.
    //
    // A track is not a picture that turns. It is a strip of ground along the path, and each corner of the strip
    // carries the tone of the ground there: a groove lies BELOW the ground, its whole inside is darker than the
    // ground, the wall on the sun's side throws its shadow over the floor, the wall that faces the sun is the
    // least dark part. So a bend changes its light as it turns, and any sun will do.
    //
    // The path in one cell runs from the middle of the edge (or the corner) it came in by to the one it leaves
    // by, bent round the cell's centre, so two cells always meet at the same point in the same direction.
    // ════════════════════════════════════════════════════════════════════
    public sealed class RM_RollLay
    {
        // Tones are brightness against the untouched ground, as the boot prints have them.
        private struct Ground
        {
            public float refLum, shadeLum, litLum;
            public byte sr, sg, sb, lr, lg, lb;
            public float drop, cast, face, rough, wobble;
        }

        private static readonly Ground Sand = Make(196, 170, 125, 44, 36, 34, 255, 236, 196, 0.21f, 0.55f, 0.90f, 0.034f, 0.021f);
        private static readonly Ground Snow = Make(222, 218, 212, 74, 81, 95, 250, 250, 250, 0.27f, 0.62f, 0.86f, 0.016f, 0.011f);
        private const float Opacity = 0.7f;                     // the default print opacity: the tones are what is seen at it
        private const float TanSun = 0.5095f;                   // a low sun, 27 degrees

        private static Ground Make(float r, float g, float b, byte sr, byte sg, byte sb, byte lr, byte lg, byte lb,
            float drop, float cast, float face, float rough, float wobble)
        {
            return new Ground
            {
                refLum = Lum(r, g, b), shadeLum = Lum(sr, sg, sb), litLum = Lum(lr, lg, lb),
                sr = sr, sg = sg, sb = sb, lr = lr, lg = lg, lb = lb, drop = drop, cast = cast, face = face, rough = rough, wobble = wobble
            };
        }

        private static float Lum(float r, float g, float b) { return 0.3f * r + 0.59f * g + 0.11f * b; }

        private List<RM_RollVert> verts;
        private List<int> tris;
        private float lx, lz;                                   // the way the light travels over the ground
        private bool old;

        public RM_RollLay(List<RM_RollVert> verts, List<int> tris, float lightX, float lightZ, bool old)
        {
            this.verts = verts;
            this.tris = tris;
            this.old = old;
            float m = (float)Math.Sqrt(lightX * lightX + lightZ * lightZ);
            lx = m > 1e-5f ? lightX / m : -0.76f;
            lz = m > 1e-5f ? lightZ / m : 0.65f;
        }

        // ── one record ───────────────────────────────────────────────────

        private static readonly int[] DX = { 0, 1, 1, 1, 0, -1, -1, -1 };
        private static readonly int[] DZ = { 1, 1, 0, -1, -1, -1, 0, 1 };

        public static int StepX(int dir) { return DX[dir & 7]; }
        public static int StepZ(int dir) { return DZ[dir & 7]; }

        /// <summary>Lays the mark of one body in one cell. <paramref name="inDir"/> is the way it was heading when it came in,
        /// <paramref name="outDir"/> when it left (0 north, clockwise, eight ways; -1 not known).</summary>
        public void Lay(RM_GaitSpec s, int x, int z, int inDir, int outDir, int tick, bool snow, float opacity)
        {
            Ground g = snow ? Snow : Sand;
            float cx = x + 0.5f, cz = z + 0.5f;
            if (s.Steps)
            {
                int d = inDir >= 0 ? inDir : outDir;
                if (d >= 0) Feet(s, g, cx, cz, d, Hash(x, z, tick), opacity);
                return;
            }
            if (!s.Rolls || (inDir < 0 && outDir < 0)) return;
            Place(BendOf(s, inDir, outDir, snow), g, cx, cz, opacity);
        }

        // ── the newer mark lies on top ───────────────────────────────────
        // Two hollows laid over each other as they are would show through each other. So a broad new track wipes what was
        // laid before it in the same cell, where it lies.

        /// <summary>Marks laid by one kind of body within this many ticks are one walk: a walk does not wipe its own tail.</summary>
        private const int OneWalk = 300;

        /// <summary>Lays all the marks of a stretch of ground, the oldest first. The list is sorted by age in place. With a
        /// cache only the marks that changed, or beside which something changed, are worked out again. In a crowd the
        /// marks beyond the newest FullVerts corners are drawn worn: without cleats, a tenth of the corners.</summary>
        public void LayAll(List<RM_RollItem> items, RM_RollCache cache = null)
        {
            items.Sort((a, b) => a.tick != b.tick ? a.tick.CompareTo(b.tick) : a.x != b.x ? a.x.CompareTo(b.x) : a.z.CompareTo(b.z));
            int n = items.Count;
            heads.Clear(); behind.Clear(); done.Clear(); crisp.Clear();
            for (int i = 0; i < n; i++)
            {
                int cell = CellKey(items[i].x, items[i].z);
                behind.Add(heads.TryGetValue(cell, out int h) ? h : -1);
                heads[cell] = i;
                done.Add(null);
                crisp.Add(false);
            }
            int laid = 0;
            for (int i = n - 1; i >= 0 && laid < MostVerts; i--)
            {
                RM_RollItem it = items[i];
                if (it.around) continue;
                if (laid > FullVerts) it.old = true;
                crisp[i] = !it.old;
                RM_LaidMark m = MarkOf(items, i, it, it.old && NextIsCrisp(items, i), cache);
                done[i] = m;
                laid += m.verts.Length;
            }
            cache?.Turn();
            for (int i = 0; i < n; i++)
            {
                RM_LaidMark m = done[i];
                if (m == null) continue;
                int first = verts.Count;
                verts.AddRange(m.verts);
                for (int k = 0; k < m.tris.Length; k++) tris.Add(first + m.tris[k]);
            }
            done.Clear();
        }

        private readonly Dictionary<int, int> heads = new Dictionary<int, int>();
        private readonly List<int> behind = new List<int>();            // the next older mark of the same cell, -1: none
        private readonly List<RM_LaidMark> done = new List<RM_LaidMark>();
        private readonly List<bool> crisp = new List<bool>();           // drawn with every cleat
        private readonly List<int> cuts = new List<int>();
        private readonly List<RM_RollVert> markVerts = new List<RM_RollVert>(2048);
        private readonly List<int> markTris = new List<int>(8192), moved = new List<int>(2048);

        private static int CellKey(int x, int z) { return (x + 8) * 8192 + z + 8; }

        /// <summary>The track goes on from this mark into one that is still crisp. A turn on the spot has a ring there.</summary>
        private bool NextIsCrisp(List<RM_RollItem> items, int i)
        {
            RM_RollItem it = items[i];
            if (!it.spec.Rolls || it.outDir < 0 || it.inDir >= 0 && Math.Abs((it.outDir - it.inDir + 12) % 8 - 4) > 2) return false;
            if (!heads.TryGetValue(CellKey(it.x + StepX(it.outDir), it.z + StepZ(it.outDir)), out int k)) return false;
            for (; k > i; k = behind[k])
                if (crisp[k] && items[k].inDir == it.outDir && items[k].spec.Equals(it.spec)) return true;
            return false;
        }

        /// <summary>From corner number first on: seen in full at the way out and gone half a step before it, or the other way round.</summary>
        private void Fade(RM_RollItem it, int first, bool toTheEnd)
        {
            float dx = StepX(it.outDir), dz = StepZ(it.outDir), len = Hyp(dx, dz);
            dx /= len; dz /= len;
            for (int i = first; i < verts.Count; i++)
            {
                RM_RollVert v = verts[i];
                float back = 0.5f * len - (v.x - it.x - 0.5f) * dx - (v.z - it.z - 0.5f) * dz;
                float seen = Smooth(1f - back / 0.5f);
                v.a = (byte)(v.a * (toTheEnd ? seen : 1f - seen) + 0.5f);
                verts[i] = v;
            }
        }

        private RM_LaidMark MarkOf(List<RM_RollItem> items, int i, RM_RollItem it, bool turnsCrisp, RM_RollCache cache)
        {
            bool broad = Broad(it);
            long key = Shape(Mix(Mix(Mix(17L, it.tick), (it.snow ? 1 : 0) | (it.old ? 2 : 0) | (turnsCrisp ? 4 : 0)), (int)(it.opacity * 1000f)), it);
            cuts.Clear();
            int byNewer = 0, known = 0;
            RM_LaidMark m = cache?.Find(key);
            for (int dx = -1; dx <= 1; dx++)
                for (int dz = -1; dz <= 1; dz++)
                {
                    if (!heads.TryGetValue(CellKey(it.x + dx, it.z + dz), out int k)) continue;
                    for (; k >= 0; k = behind[k])
                    {
                        if (k == i) continue;
                        RM_RollItem o = items[k];
                        if (!Broad(o) || k < i && !broad) continue;
                        if (o.spec.Equals(it.spec) && (Math.Abs(it.tick - o.tick) < OneWalk || (k > i ? Follows(it, o) : Follows(o, it)))) continue;
                        cuts.Add(k);
                        if (k < i) continue;
                        byNewer++;
                        if (m != null && m.cut.Contains(Shape(3L, o))) known++;
                    }
                }
            // a newer track that had cut into it is gone (rain, a broom): it is whole again
            if (m != null && known < m.cutByNewer) m = null;
            List<RM_RollVert> outVerts = verts;
            List<int> outTris = tris;
            bool open = m == null;                      // its corners lie open in markVerts
            try
            {
                if (open)
                {
                    m = new RM_LaidMark();
                    verts = markVerts; tris = markTris;
                    verts.Clear(); tris.Clear();
                    old = it.old;
                    Lay(it.spec, it.x, it.z, it.inDir, it.outDir, it.tick, it.snow, it.opacity);
                    if (turnsCrisp)
                    {
                        Fade(it, 0, false);
                        int first = verts.Count;
                        old = false;
                        Lay(it.spec, it.x, it.z, it.inDir, it.outDir, it.tick, it.snow, it.opacity);
                        Fade(it, first, true);
                    }
                    cache?.Keep(key, m);
                }
                for (int n = 0; n < cuts.Count; n++)
                {
                    int k = cuts[n];
                    RM_RollItem o = items[k];
                    // what has cut into it once stays cut, so only what is new here is done
                    if (!m.cut.Add(Shape(k > i ? 3L : 5L, o))) continue;
                    if (!open)
                    {
                        open = true;
                        verts = markVerts; tris = markTris;
                        verts.Clear(); tris.Clear();
                        verts.AddRange(m.verts);
                        for (int t = 0; t < m.tris.Length; t++) tris.Add(m.tris[t]);
                    }
                    // two hollows run into one: the new floor takes the place of all that lay there, and the new wall
                    // stands only where the old hollow has not already taken the ground away
                    float wall = broad ? Shared(it, o) : 0f;
                    if (k > i) Wipe(o, wall, null, 0f, 0, verts.Count);
                    else Wipe(o, wall, it, wall, 0, verts.Count);
                }
                m.cutByNewer = byNewer;
                if (open) Pack(m);
            }
            finally
            {
                verts = outVerts;
                tris = outTris;
            }
            return m;
        }

        /// <summary>The newer mark goes on where the older one left its cell: one track, however long the body stood between.</summary>
        private static bool Follows(RM_RollItem a, RM_RollItem b)
        {
            return a.outDir >= 0 && a.outDir == b.inDir && b.x == a.x + StepX(a.outDir) && b.z == a.z + StepZ(a.outDir);
        }

        private static float Shared(RM_RollItem a, RM_RollItem b) { return Math.Min(0.07f, 0.25f * Math.Min(a.spec.width, b.spec.width)); }

        /// <summary>What is left of the mark, without the ground that shows nothing.</summary>
        private void Pack(RM_LaidMark m)
        {
            moved.Clear();
            for (int i = 0; i < verts.Count; i++) moved.Add(-1);
            int nv = 0, nt = 0;
            for (int i = 0; i < tris.Count; i += 3)
            {
                int a = tris[i], b = tris[i + 1], c = tris[i + 2];
                if (verts[a].a + verts[b].a + verts[c].a == 0) continue;
                nt += 3;
                if (moved[a] < 0) moved[a] = nv++;
                if (moved[b] < 0) moved[b] = nv++;
                if (moved[c] < 0) moved[c] = nv++;
            }
            m.verts = new RM_RollVert[nv];
            m.tris = new ushort[nt];
            for (int i = 0; i < moved.Count; i++) if (moved[i] >= 0) m.verts[moved[i]] = verts[i];
            nt = 0;
            for (int i = 0; i < tris.Count; i += 3)
            {
                int a = tris[i], b = tris[i + 1], c = tris[i + 2];
                if (verts[a].a + verts[b].a + verts[c].a == 0) continue;
                m.tris[nt++] = (ushort)moved[a]; m.tris[nt++] = (ushort)moved[b]; m.tris[nt++] = (ushort)moved[c];
            }
        }

        private static long Mix(long h, int v) { unchecked { h = (h ^ (uint)v) * 1099511628211L; return h ^ (long)((ulong)h >> 29); } }

        private static long Shape(long h, RM_RollItem it)
        {
            h = Mix(Mix(h, it.x * 8192 + it.z), (it.inDir + 1) << 8 | (it.outDir + 1) << 4 | (int)it.spec.kind << 16 | it.spec.count << 24);
            return Mix(Mix(h, (int)(it.spec.gauge * 1000f) << 12 ^ (int)(it.spec.width * 1000f)), (int)(it.spec.length * 1000f));
        }

        /// <summary>One number for all that a stretch shows: the same number, the same picture.</summary>
        public static long Whole(List<RM_RollItem> items)
        {
            long h = 23L;
            for (int i = 0; i < items.Count; i++)
            {
                RM_RollItem it = items[i];
                h = Shape(Mix(Mix(Mix(h, it.tick), (it.snow ? 1 : 0) | (it.old ? 2 : 0) | (it.around ? 4 : 0)), (int)(it.opacity * 1000f)), it);
            }
            return h;
        }

        /// <summary>It runs through its cell and takes away what lay there. An end takes nothing: the body still stands on it.</summary>
        private static bool Broad(RM_RollItem it) { return it.spec.Rolls && it.spec.width >= 0.16f && it.inDir >= 0 && it.outDir >= 0; }

        /// <summary>Corners of the newest marks of one section that are drawn with every cleat; older ones are drawn worn.
        /// danger: a yard that treads cross all day (289 cells, three marks each, 800 corners a mark) stalls each redraw.</summary>
        public const int FullVerts = 40000;
        private const int MostVerts = 240000;       // danger: memory; the oldest marks go first

        private struct CutPoint { public float x, z, tx, tz; }

        /// <summary>One mark's line through its cell, for asking how far a point lies from its middle.</summary>
        private sealed class CutLine
        {
            private readonly CutPoint[] at = new CutPoint[11];
            private int first, last;
            private float half, off, x0, x1, z0, z1;
            private bool middle;

            public void Take(RM_RollItem it)
            {
                float cx = it.x + 0.5f, cz = it.z + 0.5f;
                Path p = default(Path);
                p.cx = cx; p.cz = cz;
                p.ax = it.inDir >= 0 ? cx - 0.5f * DX[it.inDir & 7] : cx; p.az = it.inDir >= 0 ? cz - 0.5f * DZ[it.inDir & 7] : cz;
                p.bx = it.outDir >= 0 ? cx + 0.5f * DX[it.outDir & 7] : cx; p.bz = it.outDir >= 0 ? cz + 0.5f * DZ[it.outDir & 7] : cz;
                half = 0.5f * it.spec.width;
                off = it.spec.kind == RM_GaitKind.Treads || it.spec.kind == RM_GaitKind.Wheels && it.spec.count > 1 ? 0.5f * it.spec.gauge : 0f;
                middle = it.spec.kind == RM_GaitKind.Wheels && it.spec.count == 3;
                float reach = off + half + 0.06f;
                x0 = Math.Min(p.cx, Math.Min(p.ax, p.bx)) - reach; x1 = Math.Max(p.cx, Math.Max(p.ax, p.bx)) + reach;
                z0 = Math.Min(p.cz, Math.Min(p.az, p.bz)) - reach; z1 = Math.Max(p.cz, Math.Max(p.az, p.bz)) + reach;
                first = it.inDir < 0 ? 2 : 0; last = it.outDir < 0 ? 8 : 10;             // short of a rounded end
                for (int k = first; k <= last; k++) p.At(k * 0.1f, out at[k].x, out at[k].z, out at[k].tx, out at[k].tz);
            }

            /// <summary>How deep inside the mark a point lies; below 0 outside.</summary>
            public float In(float x, float z)
            {
                if (x < x0 || x > x1 || z < z0 || z > z1) return -9f;
                float best = 9f;
                for (int k = first; k <= last; k++)
                {
                    CutPoint q = at[k];
                    float dx = x - q.x, dz = z - q.z, along = dx * q.tx + dz * q.tz;
                    if (along > 0.09f || along < -0.09f) continue;
                    float across = Math.Abs(dx * q.tz - dz * q.tx), d = off > 0f ? Math.Abs(across - off) : across;
                    if (middle && across < d) d = across;
                    if (d < best) best = d;
                }
                return half - best;
            }
        }

        private readonly CutLine cutBy = new CutLine(), cutOwn = new CutLine();

        /// <summary>Takes away the corners first..end that lie deeper than margin inside the mark by. With own, only those that
        /// are own's wall: nearer than ownWall to its edge.</summary>
        private void Wipe(RM_RollItem by, float margin, RM_RollItem? own, float ownWall, int first, int end)
        {
            if (first >= end) return;
            cutBy.Take(by);
            if (own.HasValue) cutOwn.Take(own.Value);
            for (int i = first; i < end; i++)
            {
                RM_RollVert v = verts[i];
                if (v.a == 0) continue;
                float gone = Smooth((cutBy.In(v.x, v.z) - margin + 0.05f) / 0.08f);
                if (gone <= 0f) continue;
                if (own.HasValue) gone *= Smooth((ownWall - cutOwn.In(v.x, v.z) + 0.03f) / 0.05f);
                v.a = (byte)(v.a * (1f - gone));
                verts[i] = v;
            }
        }

        // ── the bends, worked out once ───────────────────────────────────
        // The tone of a groove depends on its section, its bend and the sun, never on the cell. So each bend of each
        // kind of track is worked out once and laid again wherever a body rolls the same way; only the grain of the
        // ground and the wobble of the edges are the cell's own.

        private sealed class Row { public float x, z, rx, rz, a, cap = 1f, lo = -9f, hi = 9f; }

        private sealed class Band
        {
            public Row[] rows;
            public float[] u, tone;
            public float half;
            public bool ring;       // scuffed: worn unevenly
            public bool flip;       // its rows run the other way about
        }

        private readonly Dictionary<long, List<Band>> bends = new Dictionary<long, List<Band>>();
        private List<Band> making;

        public int BendsKept => bends.Count;

        /// <summary>Corners in one row across one groove or band of this kind.</summary>
        public int CornersAcross(RM_GaitSpec s) { Section c = SectionOf(s); Across(ref c); return us.Count; }

        private List<Band> BendOf(RM_GaitSpec s, int inDir, int outDir, bool snow)
        {
            long key = (long)s.kind | (long)s.count << 4 | (long)(s.gauge * 250f + 0.5f) << 8 | (long)(s.width * 250f + 0.5f) << 18
                | (long)(inDir + 1) << 28 | (long)(outDir + 1) << 32 | (snow ? 1L << 36 : 0L) | (old ? 1L << 37 : 0L);
            List<Band> b;
            if (bends.TryGetValue(key, out b)) return b;
            if (bends.Count > 2048) bends.Clear();
            making = b = new List<Band>();
            Build(s, snow ? Snow : Sand, inDir, outDir);
            bends[key] = b;
            return b;
        }

        private void Build(RM_GaitSpec s, Ground g, int inDir, int outDir)
        {
            Path p = default(Path);
            if (inDir >= 0) { p.ax = -0.5f * DX[inDir & 7]; p.az = -0.5f * DZ[inDir & 7]; }
            if (outDir >= 0) { p.bx = 0.5f * DX[outDir & 7]; p.bz = 0.5f * DZ[outDir & 7]; }
            int turn = inDir >= 0 && outDir >= 0 ? Math.Abs(((outDir - inDir + 12) & 7) - 4) : 0;
            if (turn >= 3)
            {
                // it stood and turned: in to the middle, a scuffed ring, and out again
                Path a = p; a.bx = 0f; a.bz = 0f;
                Path b = p; b.ax = 0f; b.az = 0f;
                bool single = s.kind != RM_GaitKind.Treads && !(s.kind == RM_GaitKind.Wheels && s.count > 1);
                float r = single ? Math.Max(0.10f, s.width * 0.56f) : s.gauge * 0.5f;
                Strip(s, g, a, 0, 1, single ? r : 0f);
                if (turn == 3) Strip(s, g, b, 1, 0, single ? r : 0f);
                Ring(s, g, r, single);
                return;
            }
            Strip(s, g, p, inDir < 0 ? 2 : 0, outDir < 0 ? 2 : 0, 0f);
        }

        private void Place(List<Band> bands, Ground g, float cx, float cz, float opacity)
        {
            for (int k = 0; k < bands.Count; k++)
            {
                Band b = bands[k];
                int first = verts.Count, across = b.u.Length, n = 0;
                for (int i = 0; i < b.rows.Length; i++)
                {
                    Row r = b.rows[i];
                    float mx = cx + r.x, mz = cz + r.z;
                    float share = 1f + 0.22f * Noise(mx * 1.9f - 31f, mz * 1.9f + 17f);
                    float left = g.wobble * Noise(mx * 3.4f - 3.1f, mz * 3.4f + 3.1f), right = g.wobble * Noise(mx * 3.4f + 3.1f, mz * 3.4f - 3.1f);
                    float a = opacity * r.a;
                    if (b.ring) a *= share = Clamp01(0.80f + 0.50f * Noise(mx * 3.1f + 40f, mz * 3.1f + 9f));       // scuffed: deep here, hardly there
                    for (int j = 0; j < across; j++)
                    {
                        float u = b.u[j];
                        float w = u + (u < 0f ? left : right) * (Math.Abs(u) > b.half * 0.5f ? 1f : 0.4f);
                        if (r.cap < 1f) w = Math.Abs(w) <= b.half ? w * r.cap : w - Math.Sign(w) * b.half * (1f - r.cap);
                        if (w < r.lo) w = r.lo; else if (w > r.hi) w = r.hi;
                        verts.Add(Vert(g, mx + r.rx * w, mz + r.rz * w, 1f + (b.tone[n++] - 1f) * share, j == 0 || j == across - 1 && u > 0.001f ? 0f : a));
                    }
                }
                Sew(first, b.rows.Length - 1, across, b.flip);
            }
        }

        private struct Path
        {
            public float ax, az, cx, cz, bx, bz;

            public void At(float t, out float x, out float z, out float tx, out float tz)
            {
                float u = 1f - t;
                x = u * u * ax + 2f * u * t * cx + t * t * bx;
                z = u * u * az + 2f * u * t * cz + t * t * bz;
                tx = u * (cx - ax) + t * (bx - cx);
                tz = u * (cz - az) + t * (bz - cz);
                float m = (float)Math.Sqrt(tx * tx + tz * tz);
                if (m < 1e-4f) { tx = bx - ax; tz = bz - az; m = (float)Math.Sqrt(tx * tx + tz * tz); }
                if (m < 1e-5f) { tx = 0f; tz = 1f; m = 1f; }
                tx /= m; tz /= m;
            }

            public float Length()
            {
                float l = 0f, px = ax, pz = az, x, z, a, b;
                for (int i = 1; i <= 8; i++) { At(i / 8f, out x, out z, out a, out b); l += Hyp(x - px, z - pz); px = x; pz = z; }
                return l;
            }
        }

        // ── the cross section ────────────────────────────────────────────

        /// <summary>Height of the ground across a groove, below 0 inside. u: from the groove's middle; s: 0..1 along one cleat.</summary>
        private struct Section
        {
            public RM_GaitKind kind;
            public float half, wall, depth, rim, bite, shade;

            public float Round => kind == RM_GaitKind.Treads ? Math.Min(half, 0.05f) : half;

            /// <summary>Half the width that is left this near to the rounded end.</summary>
            public float Chord(float end)
            {
                float r = Round, q = r - end;
                return q <= 0f ? half : half - r + (float)Math.Sqrt(Math.Max(0f, r * r - q * q));
            }

            /// <summary>How far a point lies inside the groove. end: how far it is from the groove's rounded end.</summary>
            public float In(float u, float end)
            {
                float a = Math.Abs(u);
                if (end >= half) return half - a;
                float r = Round;
                float p = a - (half - r), q = r - end;
                if (p <= 0f) return Math.Min(half - a, end);
                if (q <= 0f) return half - a;
                return r - Hyp(p, q);
            }

            public float H(float u, float s, float end)
            {
                float d = In(u, end);
                float lip = rim * (float)Math.Exp(-(d * d) / (0.045f * 0.045f));
                if (d <= 0f) return lip;
                float q = Math.Min(1f, d / wall);
                float prof = kind == RM_GaitKind.Ball
                    ? (float)Math.Sin(q * 1.5708f)                        // a bowl
                    : 1f - (float)Math.Pow(1f - q, 1.7);                  // a wall that breaks off sharply
                float h = lip - depth * prof;
                // what is dragged scores its floor along the way it went
                if (kind == RM_GaitKind.Slide) h -= 0.0045f * prof * (float)(Math.Sin(u * 61f + 0.9f) + 0.7f * Math.Sin(u * 37f));
                if (bite > 0f)
                {
                    float w = s - (float)Math.Floor(s);
                    if (kind == RM_GaitKind.ManyLegs)
                    {
                        // rows of tiny feet over its whole breadth, no two rows in step
                        float across = (u + half) / LegRow;
                        int row = (int)Math.Floor(across);
                        float e = (across - row - 0.5f) * LegRow / 0.042f, v = w + 0.38f * (row & 7);
                        h -= bite * Smooth((d - 0.03f) / 0.05f) * Bar(v - (float)Math.Floor(v)) * (float)Math.Exp(-e * e);
                    }
                    else h -= bite * Bar(w) * Smooth((d - 0.012f) / 0.03f);
                }
                return h;
            }

            public const float LegRow = 0.15f;

            private static float Bar(float w) { return Smooth((0.30f - Math.Abs(w - 0.5f)) / 0.13f); }
        }

        private Section SectionOf(RM_GaitSpec s)
        {
            Section c = default(Section);
            c.kind = s.kind;
            c.half = s.width * 0.5f;
            c.shade = 1f;
            float slump = old ? 1.35f : 1f, sunk = old ? 0.70f : 1f;
            switch (s.kind)
            {
                case RM_GaitKind.Wheels: c.wall = Math.Min(0.055f, c.half * 0.75f); c.depth = Math.Min(0.060f, 0.022f + 0.24f * s.width); c.rim = 0.008f; break;
                case RM_GaitKind.Ball: c.wall = c.half * 0.92f; c.depth = Math.Min(0.085f, 0.030f + 0.09f * s.width); c.rim = 0.009f; break;
                case RM_GaitKind.Treads: c.wall = Math.Min(0.040f, c.half * 0.5f); c.depth = 0.030f; c.rim = 0.007f; c.bite = 0.032f; break;
                case RM_GaitKind.ManyLegs: c.wall = Math.Min(0.22f, c.half * 0.6f); c.depth = 0.014f; c.rim = 0.004f; c.bite = 0.034f; c.shade = 0.80f; break;
default: c.wall = Math.Min(0.075f, c.half * 0.6f); c.depth = Math.Min(0.060f, 0.030f + 0.04f * s.width); c.rim = 0.009f; break;
            }
            c.wall = Math.Min(c.half * 0.95f, c.wall * slump);
            c.depth *= sunk; c.rim *= sunk;
            if (old) c.bite = 0f;                                   // the wind fills the cleats and the small feet first
            return c;
        }

        /// <summary>The tone (1 = untouched ground) of one point. la, lt: the light's travel across and along the track.
        /// end, away: the distance to the rounded end, and which way along the track it grows (0: no end near).</summary>
        private float Tone(ref Section c, Ground g, float u, float s, float pitch, float la, float lt, float end, float away)
        {
            const float e = 0.010f;
            float sp = pitch > 0f ? 1f / pitch : 0f;
            float h = c.H(u, s, end);
            float gu = (c.H(u + e, s, end) - c.H(u - e, s, end)) / (2f * e);
            float gs = c.bite > 0f || away != 0f && end < c.half ? (c.H(u, s + e * sp, end + e * away) - c.H(u, s - e * sp, end - e * away)) / (2f * e) : 0f;
            float direct = (1f + (gu * la + gs * lt) / TanSun) / (float)Math.Sqrt(1f + gu * gu + gs * gs);
            float cast = 0f;
            for (int i = 1; i <= 9; i++)
            {
                float t = 0.012f + 0.019f * i;
                float up = c.H(u - la * t, s - lt * t * sp, end - lt * t * away);
                float v = (up - h - t * TanSun) / (0.002f + 0.09f * t) + 0.5f;
                if (v > cast) cast = Math.Min(1f, v);
            }
            float sun = Clamp01(direct) * (1f - cast);
            float d = c.In(u, end);
            float ground = 1f + Clamp((sun * Math.Max(1f, direct) - 1f) * 0.34f, -0.028f, 0.05f);
            float inside = Clamp01(d / 0.014f + 0.5f);
            if (inside <= 0f) return ground;
            float fade = old ? 0.72f : 1f;
            float full = c.depth + c.bite;
            float dep = full > 0f ? Clamp01(-h / full) : 0f;
            float floor = 1f - g.drop * fade * ((c.kind == RM_GaitKind.ManyLegs ? 0.30f : 0.55f) + (c.kind == RM_GaitKind.ManyLegs ? 0.70f : 0.45f) * dep) * c.shade;
            float face = Smooth((direct - 1.02f) / 0.40f) * (1f - cast);
            float pit = floor + (g.face - floor) * face;
            pit = pit * sun + (1f - (1f - g.cast) * fade) * (1f - sun);
            return ground * (1f - inside) + pit * inside;
        }

        private RM_RollVert Vert(Ground g, float x, float z, float tone, float strength)
        {
            // the grain of the ground: the same everywhere on the map, so cells join
            tone += (tone < 0.97f ? 1f : 0.35f) * g.rough * Noise(x * 7.3f + 11f, z * 7.3f - 5f);
            float dv = tone - 1f;
            float sh = Clamp((-dv - 0.004f) / (Opacity * (1f - g.shadeLum / g.refLum)), 0f, 0.97f);
            float li = Clamp((dv - 0.004f) / (Opacity * (g.litLum / g.refLum - 1f)), 0f, 0.80f);
            bool lit = li > sh;
            float a = Math.Max(sh, li) * strength;
            return new RM_RollVert { x = x, z = z, r = lit ? g.lr : g.sr, g = lit ? g.lg : g.sg, b = lit ? g.lb : g.sb, a = (byte)(255f * Clamp01(a) + 0.5f) };
        }

        // ── the strip ────────────────────────────────────────────────────

        private readonly List<float> us = new List<float>(24);

        private void Across(ref Section c)
        {
            us.Clear();
            float w = c.half, k = c.wall;
            if (old)
            {
                // worn: a soft hollow needs few corners
                us.Add(-w - 0.030f); us.Add(-w + 0.006f); us.Add(-w + k);
                int mid = (int)((w - k) * 2f / 0.16f);
                for (int i = 1; i <= mid; i++) us.Add(-w + k + (w - k) * 2f * i / (mid + 1));
                if (w - k > 0.004f) us.Add(w - k);
                us.Add(w - 0.006f); us.Add(w + 0.030f);
                return;
            }
            bool thin = c.kind == RM_GaitKind.Treads || c.kind == RM_GaitKind.Wheels;     // many corners already: a plainer rim
            if (!thin) us.Add(-w - 0.075f);
            us.Add(-w - 0.030f); us.Add(-w - 0.003f); us.Add(-w + 0.010f); us.Add(-w + 0.5f * k); us.Add(-w + k);
            float from = -w + k, to = w - k, gap = c.kind == RM_GaitKind.Treads ? 0.07f : c.kind == RM_GaitKind.Slide ? 0.032f : c.kind == RM_GaitKind.ManyLegs ? (c.bite > 0f ? 0.0375f : 0.12f) : 0.055f;
            int n = Math.Min(c.kind == RM_GaitKind.ManyLegs ? 40 : 14, (int)Math.Floor((to - from) / gap));
            for (int i = 1; i < n; i++) us.Add(from + (to - from) * i / n);
            if (to - from > 0.004f) us.Add(to);
            us.Add(w - 0.5f * k); us.Add(w - 0.010f); us.Add(w + 0.003f); us.Add(w + 0.030f);
            if (!thin) us.Add(w + 0.075f);
        }

        /// <summary>One stretch. The ends: 0 goes on in the next cell, 1 runs into a ring, 2 stops there in a rounded end.</summary>
        private void Strip(RM_GaitSpec s, Ground g, Path p, int from, int to, float into)
        {
            float len = p.Length();
            if (len < 0.01f) return;
            Section c = SectionOf(s);
            Across(ref c);
            float bend = Math.Abs((p.cx - p.ax) * (p.bz - p.cz) - (p.cz - p.az) * (p.bx - p.cx));
            int cleats = 0, steps;
            float pitch = 0f;
            if (c.bite > 0f)
            {
                pitch = s.kind == RM_GaitKind.ManyLegs ? 0.135f : 0.15f;
                cleats = Math.Max(1, (int)Math.Round(len / pitch));
                pitch = len / cleats;
                steps = cleats * 4;
            }
            else steps = Math.Max(3, (int)Math.Round(len * (from == 2 || to == 2 ? 22f : bend > 0.01f ? (old ? 7f : 11f) : old ? 4f : 7f)));
            int n = s.kind == RM_GaitKind.Wheels ? s.count : s.kind == RM_GaitKind.Treads ? 2 : 1;
            for (int i = 0; i < n; i++)
                Ribbon(ref c, g, p, n == 1 ? 0f : s.gauge * (i / (float)(n - 1) - 0.5f), steps, cleats, pitch, from, to, len, into);
        }

        private void Ribbon(ref Section c, Ground g, Path p, float off, int steps, int cleats, float pitch, int from, int to, float len, float into)
        {
            Band b = new Band { rows = new Row[steps + 1], u = us.ToArray(), half = c.half };
            int across = us.Count;
            b.tone = new float[across * (steps + 1)];
            bool straight = from == 0 && to == 0 && Math.Abs((p.cx - p.ax) * (p.bz - p.cz) - (p.cz - p.az) * (p.bx - p.cx)) < 1e-4f;
            for (int i = 0; i <= steps; i++)
            {
                float t = i / (float)steps, x, z, tx, tz;
                p.At(t, out x, out z, out tx, out tz);
                float rx = tz, rz = -tx;                                    // to the right of the way it goes
                float la = lx * rx + lz * rz, lt = lx * tx + lz * tz;
                // inside a tight bend the inner groove turns about its own corner; nothing crosses the bend's centre (lo, hi)
                float o = off, radius = Radius(p, t);
                // from a standing end the path starts slowly: the way gone is t squared
                float gone = from != 0 ? len * t * t : 9f, left = to != 0 ? len * (1f - t) * (1f - t) : 9f;
                float end = from == 2 ? gone : 9f, away = from == 2 ? 1f : 0f, alpha = 1f;
                if (to == 2 && left < end) { end = left; away = -1f; }
                if (from == 1 || to == 1) alpha = Smooth((Math.Min(gone, left) - 0.35f * into) / (0.65f * into + 0.05f));
                Row row = new Row { x = x + rx * o, z = z + rz * o, rx = rx, rz = rz, a = alpha };
                if (end < c.half) row.cap = c.Chord(end) / c.half;
                if (Math.Abs(radius) < 50f) { if (radius > 0f) row.hi = 0.97f * (radius - o); else row.lo = 0.97f * (radius - o); }
                b.rows[i] = row;
                float phase = cleats > 0 ? t * cleats : 0f;
                // on a straight stretch the tones come again with every cleat
                int again = cleats > 0 ? steps / cleats : 1;
                if (straight && i >= again)
                {
                    Array.Copy(b.tone, (i - again) * across, b.tone, i * across, across);
                    continue;
                }
                for (int j = 0; j < across; j++)
                {
                    float u = us[j];
                    if (row.cap < 1f) u = Math.Abs(u) <= c.half ? u * row.cap : u - Math.Sign(u) * c.half * (1f - row.cap);
                    b.tone[i * across + j] = Tone(ref c, g, u, phase, pitch, la, lt, end, away);
                }
            }
            making.Add(b);
        }

        /// <summary>Signed radius of the bend, positive when it bends to the right.</summary>
        private static float Radius(Path p, float t)
        {
            float u = 1f - t;
            float dx = 2f * (u * (p.cx - p.ax) + t * (p.bx - p.cx)), dz = 2f * (u * (p.cz - p.az) + t * (p.bz - p.cz));
            float ex = 2f * (p.ax - 2f * p.cx + p.bx), ez = 2f * (p.az - 2f * p.cz + p.bz);
            float cross = dz * ex - dx * ez;
            float m = dx * dx + dz * dz;
            return Math.Abs(cross) < 1e-4f ? 1e6f : (float)(m * Math.Sqrt(m)) / cross;
        }

        private void Sew(int first, int steps, int across, bool flip)
        {
            for (int i = 0; i < steps; i++)
            {
                for (int j = 0; j < across - 1; j++)
                {
                    int a = first + i * across + j, b = a + 1, c = a + across, d = c + 1;
                    if (verts[a].a + verts[b].a + verts[c].a + verts[d].a == 0) continue;
                    // clockwise from above, as the game's planes are
                    tris.Add(a); tris.Add(flip ? b : c); tris.Add(flip ? c : b);
                    tris.Add(b); tris.Add(flip ? d : c); tris.Add(flip ? c : d);
                }
            }
        }

        // ── a turn on the spot ───────────────────────────────────────────

        /// <summary>single: one groove in the middle grinds a round hollow; two or three wear a ring at their gauge.</summary>
        private void Ring(RM_GaitSpec s, Ground g, float radius, bool single)
        {
            RM_GaitSpec r = s;
            r.kind = RM_GaitKind.Ball;
            r.width = single ? radius * 2f : Clamp(s.width * 1.1f, 0.06f, radius * 1.5f);
            Section c = SectionOf(r);
            c.depth *= single ? 1.1f : 0.75f;
            if (s.kind == RM_GaitKind.ManyLegs) { c.depth *= 0.6f; c.shade = 0.72f; }
            Across(ref c);
            if (single)
            {
                // from the outside in to the middle
                int half = 0;
                while (half < us.Count && us[half] < -0.001f) half++;
                us.RemoveRange(half, us.Count - half);
                us.Add(0f);
            }
            int steps = Math.Max(16, (int)(radius * 60f)), across = us.Count;
            Band b = new Band { rows = new Row[steps + 1], u = us.ToArray(), half = c.half, ring = true, flip = !single, tone = new float[across * (steps + 1)] };
            for (int i = 0; i <= steps; i++)
            {
                double a = 2.0 * Math.PI * i / steps;
                float rx = (float)Math.Sin(a), rz = (float)Math.Cos(a);
                if (single) { rx = -rx; rz = -rz; }
                float la = lx * rx + lz * rz, at = single ? 0f : radius;
                b.rows[i] = new Row { x = rx * at, z = rz * at, rx = rx, rz = rz, a = 1f };
                for (int j = 0; j < across; j++) b.tone[i * across + j] = Tone(ref c, g, us[j], 0f, 0f, la, 0f, 9f, 0f);
            }
            making.Add(b);
        }

        // ── feet of metal ────────────────────────────────────────────────

        private void Feet(RM_GaitSpec s, Ground g, float cx, float cz, int dir, int hash, float opacity)
        {
            float step = (dir & 1) != 0 ? 1.41421356f : 1f;
            double a = dir * Math.PI / 4.0;
            float fx = (float)Math.Sin(a), fz = (float)Math.Cos(a), rx = fz, rz = -fx;
            uint h = (uint)hash;
            if (s.kind == RM_GaitKind.Pits)
            {
                int rows = (s.count + 1) / 2;
                for (int i = 0; i < s.count; i++)
                {
                    float side = s.count == 3 ? (i == 0 ? 0f : i == 1 ? -1f : 1f) : (i & 1) == 0 ? -1f : 1f;
                    int row = s.count == 3 ? (i == 0 ? 1 : 0) : i / 2;
                    float along = rows == 1 ? 0f : (row / (float)(rows - 1) - 0.5f) * s.length;
                    // the middle legs stand widest, and the two sides step in turn
                    float wide = rows > 2 && row > 0 && row < rows - 1 ? 1.12f : 1f;
                    along += (side > 0f ? 0.16f : -0.16f) * step + Jit(ref h) * 0.05f;
                    float off = side * 0.5f * s.gauge * wide + Jit(ref h) * 0.035f;
                    float r = 0.5f * s.width * (1f + 0.12f * Jit(ref h));
                    Dish(g, cx + fx * along + rx * off, cz + fz * along + rz * off, fx, fz, r, r * 1.12f, 0.55f, opacity);
                }
                return;
            }
            for (int i = 0; i < 2; i++)
            {
                float side = i == 0 ? -1f : 1f;
                float along = (i - 0.5f) * 0.5f * step + 0.03f * Jit(ref h), off = side * 0.5f * s.gauge + 0.015f * Jit(ref h);
                double turn = a + side * 0.09 + 0.06 * Jit(ref h);
                float gx = (float)Math.Sin(turn), gz = (float)Math.Cos(turn), qx = gz, qz = -gx;
                float px = cx + fx * along + rx * off, pz = cz + fz * along + rz * off;
                if (s.kind == RM_GaitKind.Plates)
                {
                    Dish(g, px, pz, gx, gz, 0.5f * s.width, 0.5f * s.length, 0.22f, opacity);
                    continue;
                }
                // three toes spread from one heel
                float toe = s.length * 0.60f, back = s.length * 0.22f;
                for (int k = -1; k <= 1; k++)
                {
                    double ta = turn + k * 0.62;
                    float vx = (float)Math.Sin(ta), vz = (float)Math.Cos(ta), l = k == 0 ? toe : toe * 0.88f;
                    Dish(g, px - gx * back + vx * l * 0.52f, pz - gz * back + vz * l * 0.52f, vx, vz, s.width * 0.21f, l * 0.52f, 0.7f, opacity);
                }
                Dish(g, px - gx * (back + s.width * 0.10f), pz - gz * (back + s.width * 0.10f), gx, gz, s.width * 0.26f, s.width * 0.24f, 0.8f, opacity);
            }
        }

        private static readonly float[] DishRings = { 1.30f, 1.06f, 0.97f, 0.78f, 0.45f };

        /// <summary>One foot: a hollow with a hard edge. round: 1 an ellipse, 0 a rectangle.</summary>
        private void Dish(Ground g, float x, float z, float fx, float fz, float halfW, float halfL, float round, float opacity)
        {
            const int Seg = 16;
            float rx = fz, rz = -fx;
            float size = Math.Min(halfW, halfL), depth = Math.Min(0.062f, 0.022f + 0.30f * size) * (old ? 0.7f : 1f);
            float wall = Math.Max(0.02f, Math.Min(0.06f, size * 0.5f)) * (old ? 1.35f : 1f);
            float fade = old ? 0.72f : 1f;
            int first = verts.Count, rings = DishRings.Length;
            double power = Math.Min(1.0, 0.36 + 1.17 * round);         // superellipse: 1 is round, less is squarer
            // how far the lip's shadow falls over the floor
            float reach = depth / TanSun;
            for (int k = 0; k < rings; k++)
            {
                for (int i = 0; i < Seg; i++)
                {
                    double t = 2.0 * Math.PI * i / Seg;
                    float cu = (float)(Math.Sign(Math.Sin(t)) * Math.Pow(Math.Abs(Math.Sin(t)), power));
                    float cv = (float)(Math.Sign(Math.Cos(t)) * Math.Pow(Math.Abs(Math.Cos(t)), power));
                    float u = cu * halfW, v = cv * halfL;
                    float m = Math.Max(1e-4f, Hyp(u, v)), nu = u / m, nv = v / m;
                    float q = DishRings[k];
                    float ru = u * q, rv = v * q;
                    if (q > 1f) { float add = (q - 1f) * (0.11f + 0.2f * size); ru = u + nu * add * 1.0f; rv = v + nv * add; }
                    float wx = x + rx * ru + fx * rv, wz = z + rz * ru + fz * rv;
                    // the outline's outward normal in the world, against the light
                    float nx = rx * nu + fx * nv, nz = rz * nu + fz * nv;
                    float face = nx * lx + nz * lz;                      // > 0: this wall faces the sun
                    float tone;
                    if (k == 0) tone = 1f;
                    else if (k == 1) tone = 1f + (face < 0f ? 0.020f : -0.02f) * Math.Abs(face);
                    else
                    {
                        float deep = k == 2 ? 0.75f : 1f;
                        float floor = 1f - g.drop * fade * deep;
                        // the shadow of the lip up the light from here
                        float back = q * m * -face;                      // how near the shading lip is, along the light
                        float lipGap = Math.Max(0f, (1f - q) * m / Math.Max(0.35f, -face));
                        float inShade = face < 0f ? Clamp01((reach - lipGap) / (0.4f * reach) + 0.2f) * Clamp01(-face * 2.2f) : 0f;
                        float lit = face > 0f && (1f - q) * m < wall ? Smooth(face * 1.3f) : 0f;
                        tone = floor + (g.face - floor) * lit;
                        tone = tone + ((1f - (1f - g.cast) * fade) - tone) * inShade;
                    }
                    verts.Add(Vert(g, wx, wz, tone, k == 0 ? 0f : opacity));
                }
            }
            int mid = verts.Count;
            verts.Add(Vert(g, x, z, 1f - g.drop * fade - (reach > size ? 0.10f : 0f), opacity));
            for (int k = 0; k < rings - 1; k++)
            {
                for (int i = 0; i < Seg; i++)
                {
                    int a = first + k * Seg + i, b = first + k * Seg + (i + 1) % Seg, c = a + Seg, d = b + Seg;
                    tris.Add(a); tris.Add(b); tris.Add(c);
                    tris.Add(b); tris.Add(d); tris.Add(c);
                }
            }
            int last = first + (rings - 1) * Seg;
            for (int i = 0; i < Seg; i++) { tris.Add(last + i); tris.Add(last + (i + 1) % Seg); tris.Add(mid); }
        }

        // ── small arithmetic ─────────────────────────────────────────────

        private static float Jit(ref uint h)
        {
            h = h * 1664525u + 1013904223u;
            return ((h >> 16) & 0xFFF) / 2047.5f - 1f;
        }

        public static int Hash(int x, int z, int tick)
        {
            unchecked
            {
                uint h = (uint)(x * 73856093) ^ (uint)(z * 83492791) ^ (uint)(tick * 19349663);
                h ^= h >> 13; h *= 1274126177u; h ^= h >> 16;
                return (int)h;
            }
        }

        /// <summary>Smooth noise of the place, about -1..1. The same for every cell that shares the place.</summary>
        private static float Noise(float x, float z)
        {
            int ix = (int)(x + 4096f) - 4096, iz = (int)(z + 4096f) - 4096;       // the floor, for any map
            float fx = x - ix, fz = z - iz;
            fx = fx * fx * (3f - 2f * fx); fz = fz * fz * (3f - 2f * fz);
            float a = Lat(ix, iz), b = Lat(ix + 1, iz), c = Lat(ix, iz + 1), d = Lat(ix + 1, iz + 1);
            return (a + (b - a) * fx) * (1f - fz) + (c + (d - c) * fx) * fz;
        }

        private static float Lat(int x, int z) { return Lattice[(z & 127) << 7 | (x & 127)]; }

        private static readonly float[] Lattice = MakeLattice();

        private static float[] MakeLattice()
        {
            var a = new float[128 * 128];
            for (int i = 0; i < a.Length; i++) a[i] = (Hash(i & 127, i >> 7, 77) & 0xFFFF) / 32767.5f - 1f;
            return a;
        }
        private static float Smooth(float x) { x = Clamp01(x); return x * x * (3f - 2f * x); }
        private static float Clamp01(float v) { return v < 0f ? 0f : v > 1f ? 1f : v; }
        private static float Clamp(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
        private static float Hyp(float x, float z) { return (float)Math.Sqrt(x * x + z * z); }
    }
}
