using System;
using System.Collections.Generic;
using System.IO;

namespace RimMandrake.CreatureBehaviors
{
    /// <summary>One body's mark in one cell: the way it came in, the way it left, and which kind of track.</summary>
    public struct RM_RollRecord
    {
        public int cell;
        public int tick;
        public sbyte inDir;     // 0..7 as it headed when it came in (0 north, clockwise); -1: it started here
        public sbyte outDir;    // 0..7 as it headed when it left; -1: it stopped here (or is still here)
        public ushort style;    // index into the owner's list of gaits
    }

    // ════════════════════════════════════════════════════════════════════
    // The store of wheel tracks, treads, troughs and metal feet. System-only, so the offline self test compiles
    // this file. RM_MapComponent_TrackGrid is the only owner.
    //
    // A footprint is one record a cell, the newest on top. A wheel track cannot be: two tracks that cross must both
    // stay whole. So a cell holds up to PerCell records, the newest first. A second pass along the same line in a
    // cell replaces the first (a droid that goes to and fro wears one track, not three).
    //
    // A fixed number of slots: a new record takes a free one, and in a full store the oldest record's. Nothing grows.
    // ════════════════════════════════════════════════════════════════════
    public sealed class RM_RollPool
    {
        public const int PerCell = 3;
        private const byte Version = 1;

        private readonly int width, height;
        private int[] firstOf;              // cell -> its newest slot, -1 none
        private int[] cell, tick, next;     // by slot; cell -1: free
        private sbyte[] ins, outs;
        private ushort[] style;
        private int[] elder, younger;       // by slot: the records in the order they were laid
        private int oldest, newest, free;   // free: the first free slot, the others follow in next

        public int Count { get; private set; }
        public int Capacity => cell.Length;

        public RM_RollPool(int width, int height, int capacity)
        {
            this.width = width;
            this.height = height;
            firstOf = new int[width * height];
            for (int i = 0; i < firstOf.Length; i++) firstOf[i] = -1;
            Alloc(Math.Max(16, capacity));
        }

        private void Alloc(int n)
        {
            cell = new int[n]; tick = new int[n]; next = new int[n];
            ins = new sbyte[n]; outs = new sbyte[n]; style = new ushort[n];
            elder = new int[n]; younger = new int[n];
            for (int i = 0; i < n; i++) { cell[i] = -1; next[i] = i + 1 < n ? i + 1 : -1; }
            oldest = newest = -1;
            free = 0;
            Count = 0;
        }

        /// <summary>Lays a new record on top of its cell. Returns the cell that lost its oldest record to it, or -1.</summary>
        public int Write(int c, int now, int inDir, int outDir, ushort kind)
        {
            if (c < 0 || c >= firstOf.Length) return -1;
            int lost = -1;
            if (free < 0)
            {
                lost = cell[oldest];
                Unlink(oldest);
            }
            int s = free;
            free = next[s];
            elder[s] = newest; younger[s] = -1;
            if (newest >= 0) younger[newest] = s; else oldest = s;
            newest = s;
            cell[s] = c; tick[s] = now; ins[s] = (sbyte)inDir; outs[s] = (sbyte)outDir; style[s] = kind;
            next[s] = firstOf[c];
            firstOf[c] = s;
            Count++;
            Tidy(c);
            return lost;
        }

        /// <summary>A body of this kind leaves the cell: its record there gets its way out. False when the cell holds no open
        /// record of the kind (it stood there before the ground took tracks, or the wind took it).</summary>
        public bool Leave(int c, int outDir, ushort kind)
        {
            if (c < 0 || c >= firstOf.Length) return false;
            for (int s = firstOf[c]; s >= 0; s = next[s])
            {
                if (style[s] != kind || outs[s] >= 0) continue;
                outs[s] = (sbyte)outDir;
                Tidy(c);
                return true;
            }
            return false;
        }

        /// <summary>The records of one cell, the newest first. Returns how many; into needs room for PerCell.</summary>
        public int At(int c, RM_RollRecord[] into)
        {
            int n = 0;
            if (c < 0 || c >= firstOf.Length) return 0;
            for (int s = firstOf[c]; s >= 0 && n < into.Length; s = next[s])
                into[n++] = new RM_RollRecord { cell = c, tick = tick[s], inDir = ins[s], outDir = outs[s], style = style[s] };
            return n;
        }

        /// <summary>Whether a track of this kind goes on over the edge between a cell and the cell c next to it. dir: the way
        /// from the first cell to c. A body that came back over the same edge counts too.</summary>
        public bool GoesOn(int c, int dir, ushort kind)
        {
            if (c < 0 || c >= firstOf.Length) return false;
            for (int s = firstOf[c]; s >= 0; s = next[s])
                if (style[s] == kind && (ins[s] == dir || outs[s] == ((dir + 4) & 7))) return true;
            return false;
        }

        public bool Any(int c) { return c >= 0 && c < firstOf.Length && firstOf[c] >= 0; }

        public bool Clear(int c)
        {
            if (!Any(c)) return false;
            while (firstOf[c] >= 0) Unlink(firstOf[c]);
            return true;
        }

        public int ClearRect(int minX, int minZ, int maxX, int maxZ, Action<int> onCell)
        {
            int n = 0;
            for (int z = Math.Max(0, minZ); z <= Math.Min(height - 1, maxZ); z++)
                for (int x = Math.Max(0, minX); x <= Math.Min(width - 1, maxX); x++)
                    if (Clear(z * width + x)) { n++; onCell?.Invoke(z * width + x); }
            return n;
        }

        public void ClearAll()
        {
            for (int s = 0; s < cell.Length; s++) if (cell[s] >= 0) Unlink(s);
        }

        /// <summary>Calls onCell for each record that grew one drawn age step between two ticks.</summary>
        public int AgedBetween(int before, int now, Func<int, int> stepOf, Action<int> onCell)
        {
            int n = 0;
            for (int s = 0; s < cell.Length; s++)
            {
                if (cell[s] < 0 || stepOf(before - tick[s]) == stepOf(now - tick[s])) continue;
                n++;
                onCell?.Invoke(cell[s]);
            }
            return n;
        }

        /// <summary>A new cap; the newest records are the ones that stay.</summary>
        public void Resize(int capacity)
        {
            capacity = Math.Max(16, capacity);
            if (capacity == cell.Length) return;
            List<RM_RollRecord> all = Oldest();
            for (int i = 0; i < firstOf.Length; i++) firstOf[i] = -1;
            Alloc(capacity);
            for (int i = Math.Max(0, all.Count - capacity); i < all.Count; i++) Write(all[i].cell, all[i].tick, all[i].inDir, all[i].outDir, all[i].style);
        }

        /// <summary>Every record, the oldest first.</summary>
        private List<RM_RollRecord> Oldest()
        {
            var all = new List<RM_RollRecord>(Count);
            for (int s = oldest; s >= 0; s = younger[s])
                all.Add(new RM_RollRecord { cell = cell[s], tick = tick[s], inDir = ins[s], outDir = outs[s], style = style[s] });
            return all;
        }

        // ── one cell's list ──────────────────────────────────────────────

        private void Unlink(int s)
        {
            int c = cell[s];
            if (firstOf[c] == s) firstOf[c] = next[s];
            else
            {
                int p = firstOf[c];
                while (p >= 0 && next[p] != s) p = next[p];
                if (p >= 0) next[p] = next[s];
            }
            if (elder[s] >= 0) younger[elder[s]] = younger[s]; else oldest = younger[s];
            if (younger[s] >= 0) elder[younger[s]] = elder[s]; else newest = elder[s];
            cell[s] = -1;
            next[s] = free;
            free = s;
            Count--;
        }

        /// <summary>Drops what a newer pass along the same line has worn away, then all but the newest PerCell.</summary>
        private void Tidy(int c)
        {
            int n = 0;
            for (int s = firstOf[c]; s >= 0;)
            {
                int after = next[s];
                n++;
                bool drop = n > PerCell;
                for (int t = firstOf[c]; !drop && t != s; t = next[t]) drop = style[t] == style[s] && SameLine(t, s);
                if (drop) { Unlink(s); n--; }
                s = after;
            }
        }

        /// <summary>The same two sides of the cell, whichever way it went.</summary>
        private bool SameLine(int a, int b)
        {
            if (ins[a] < 0 || outs[a] < 0 || ins[b] < 0 || outs[b] < 0) return false;
            int a0 = (ins[a] + 4) & 7, b0 = (ins[b] + 4) & 7;
            return a0 == b0 && outs[a] == outs[b] || a0 == outs[b] && outs[a] == b0;
        }

        // ── save ─────────────────────────────────────────────────────────

        public byte[] ToBytes()
        {
            List<RM_RollRecord> all = Oldest();
            using (var ms = new MemoryStream(9 + all.Count * 12))
            using (var w = new BinaryWriter(ms))
            {
                w.Write(Version); w.Write(width); w.Write(height); w.Write(all.Count);
                foreach (RM_RollRecord r in all) { w.Write(r.cell); w.Write(r.tick); w.Write(r.inDir); w.Write(r.outDir); w.Write(r.style); }
                w.Flush();
                return ms.ToArray();
            }
        }

        public static RM_RollPool FromBytes(byte[] data, int width, int height, int capacity, out string error)
        {
            error = null;
            try
            {
                using (var r = new BinaryReader(new MemoryStream(data)))
                {
                    byte v = r.ReadByte();
                    if (v != Version) { error = "unknown version " + v; return null; }
                    int w = r.ReadInt32(), h = r.ReadInt32(), n = r.ReadInt32();
                    if (w != width || h != height) { error = "made for a map of " + w + "x" + h; return null; }
                    if (n < 0 || n > (data.Length - 13) / 12) { error = "cut short"; return null; }
                    var pool = new RM_RollPool(width, height, capacity);
                    for (int i = 0; i < n; i++)
                    {
                        int c = r.ReadInt32(), t = r.ReadInt32();
                        sbyte a = r.ReadSByte(), b = r.ReadSByte();
                        ushort s = r.ReadUInt16();
                        if (c < 0 || c >= width * height || a < -1 || a > 7 || b < -1 || b > 7) { error = "a record is damaged"; return null; }
                        pool.Write(c, t, a, b, s);
                    }
                    return pool;
                }
            }
            catch (Exception e) { error = e.Message; return null; }
        }
    }
}
