// Selftest for FOOTPRINT_TRACK_GRID_1 (the footprint grid, mandrake.rm.creaturebehaviors).
//
// REAL, compiled straight from production source: RM_TrackPool — the cap, the
// eviction order (small animals, then the rest, then the oldest protected),
// overwrite on re-step, ClearCell/ClearRect, resize, the downwind sweep order,
// the classification every pawn step goes through, and the packed save format.
//
// Item criteria this proves offline:
//   1. 6,000+ steps on a surface leave exactly the cap in records; humanlike
//      and bs >= 1.5 records survive a flood of small-animal records.
//   3. save/load round-trips byte-identical (ToBytes -> FromBytes -> ToBytes).
//   2 (in part). Classify has no visibility input, so an invisible pawn is
//      recorded exactly like a seen one — asserted on the signature, below.
// NOT covered (needs a live map): the Harmony postfix firing, the section
// layer drawing, "no Thing count change" (the pool holds no Things by type —
// asserted structurally below), and the biomes' XML + eraser wiring.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;

namespace RimMandrake.CreatureBehaviors.SelfTest
{
    internal static class Program
    {
        private static readonly List<string> Pass = new List<string>();
        private static readonly List<string> Fail = new List<string>();

        private static readonly byte SmallAnimal = RM_TrackPool.Classify(false, false, true, 0.3f, false, 0f);
        private static readonly byte MediumAnimal = RM_TrackPool.Classify(false, false, true, 1.0f, false, 90f);
        private static readonly byte Human = RM_TrackPool.Classify(true, false, false, 1.0f, false, 180f);
        private static readonly byte LargeAnimal = RM_TrackPool.Classify(false, false, true, 1.5f, false, 270f);

        private static void Case(string name, Action fn)
        {
            try
            {
                fn();
                Pass.Add(name);
            }
            catch (Exception e)
            {
                Fail.Add(name + ": " + e.Message);
            }
        }

        private static void Check(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static int Main()
        {
            Case("classification: tiers", () =>
            {
                Check(RM_TrackPool.TierOf(SmallAnimal) == 0, "small animal not tier 0");
                Check(RM_TrackPool.TierOf(MediumAnimal) == 1, "medium animal not tier 1");
                Check(RM_TrackPool.TierOf(Human) == 2, "humanlike not protected");
                Check(RM_TrackPool.TierOf(LargeAnimal) == 2, "bs 1.5 animal not protected");
                Check(RM_TrackPool.TierOf(RM_TrackPool.Classify(false, false, true, 1.49f, false, 0f)) == 1, "bs 1.49 protected");
                Check(RM_TrackPool.TierOf(RM_TrackPool.Classify(true, false, false, 0.2f, false, 0f)) == 2, "small humanlike (a child) not protected");
                Check(RM_TrackPool.TierOf(RM_TrackPool.Classify(false, true, false, 0.3f, false, 0f)) == 1, "small mech should be tier 1, not small-animal tier");
            });

            Case("classification: direction, drag, unpack", () =>
            {
                Check(RM_TrackPool.QuantizeDirection(0f) == 0, "0deg");
                Check(RM_TrackPool.QuantizeDirection(90f) == 2, "90deg");
                Check(RM_TrackPool.QuantizeDirection(225f) == 5, "225deg");
                Check(RM_TrackPool.QuantizeDirection(359f) == 0, "359deg");
                Check(RM_TrackPool.QuantizeDirection(-45f) == 7, "-45deg");
                var r = new RM_TrackRecord { bits = RM_TrackPool.Classify(true, false, false, 1f, true, 135f) };
                Check(r.Drag, "crawler not drag");
                Check(r.Direction == 3 && Math.Abs(r.Angle - 135f) < 0.01f, "angle round-trip");
                Check(r.Source == RM_TrackSource.Humanlike && r.Size == RM_TrackSize.Medium, "unpack source/size");
            });

            Case("criterion 2: no visibility input exists to filter on", () =>
            {
                MethodInfo m = typeof(RM_TrackPool).GetMethod("Classify");
                string[] names = m.GetParameters().Select(p => p.Name.ToLowerInvariant()).ToArray();
                Check(!names.Any(n => n.Contains("visib") || n.Contains("invis") || n.Contains("seen")),
                    "Classify grew a visibility parameter: " + string.Join(",", names));
            });

            Case("invisible flag: carried, counted, does not change tier, survives save/load", () =>
            {
                var p = new RM_TrackPool(50, 50, 100);
                ushort hidden = RM_TrackPool.PackStyle(3, true);
                ushort seen = RM_TrackPool.PackStyle(3, false);
                p.Write(10, 1, SmallAnimal, hidden);
                p.Write(11, 2, Human, hidden);
                p.Write(12, 3, Human, seen);
                Check(p.TryGet(10, out RM_TrackRecord r) && r.Invisible && r.StyleIndex == 3, "flag/index not unpacked");
                Check(p.TryGet(12, out r) && !r.Invisible && r.StyleIndex == 3, "seen print flagged");
                Check(p.InvisibleCount == 2 && p.CountInvisible() == 2, "invisible count " + p.InvisibleCount + "/" + p.CountInvisible());
                Check(RM_TrackPool.TierOf(SmallAnimal) == 0, "flag must not touch tier bits");
                p.Write(11, 4, Human, seen);       // overwrite a flagged record with a seen one
                Check(p.InvisibleCount == 1 && p.CountInvisible() == 1, "overwrite did not unflag");
                p.Clear(10);
                Check(p.InvisibleCount == 0 && p.CountInvisible() == 0, "clear did not unflag");
                p.Write(13, 5, Human, hidden);
                byte[] a = p.ToBytes();
                RM_TrackPool q = RM_TrackPool.FromBytes(a, 50, 50, 0, out string err);
                Check(q != null && q.InvisibleCount == 1 && q.TryGet(13, out r) && r.Invisible, "flag lost on load: " + err);
                // Fill past the cap with flagged small animals: the incremental count must track evictions.
                var e = new RM_TrackPool(100, 100, 50);
                for (int i = 0; i < 500; i++) e.Write(i, i, SmallAnimal, RM_TrackPool.PackStyle(0, i % 2 == 0));
                Check(e.InvisibleCount == e.CountInvisible(), "count drifted under eviction: " + e.InvisibleCount + " vs " + e.CountInvisible());
                e.Resize(20);
                Check(e.InvisibleCount == e.CountInvisible(), "count drifted on resize");
                e.ClearAll();
                Check(e.InvisibleCount == 0, "ClearAll left a count");
            });

            Case("criterion 1: 7,000 steps on distinct cells leave exactly the cap (6,000)", () =>
            {
                var pool = new RM_TrackPool(200, 200, RM_TrackPool.DefaultCapacity);
                for (int i = 0; i < 7000; i++) pool.Write(i, i, MediumAnimal, 0);
                Check(pool.Count == 6000, "count " + pool.Count);
                // The oldest 1,000 are the ones that went.
                Check(!pool.Has(0) && !pool.Has(999) && pool.Has(1000) && pool.Has(6999), "evicted wrong records (age)");
            });

            Case("criterion 1: humanlike + bs>=1.5 survive a 30,000-step small-animal flood", () =>
            {
                var pool = new RM_TrackPool(250, 250, RM_TrackPool.DefaultCapacity);
                int cell = 0, tick = 0;
                var protectedCells = new List<int>();
                for (int i = 0; i < 400; i++) { pool.Write(cell, tick++, Human, 1); protectedCells.Add(cell++); }
                for (int i = 0; i < 400; i++) { pool.Write(cell, tick++, LargeAnimal, 2); protectedCells.Add(cell++); }
                for (int i = 0; i < 30000; i++) pool.Write(cell++, tick++, SmallAnimal, 3);
                Check(pool.Count == 6000, "count " + pool.Count);
                Check(protectedCells.All(pool.Has), "a protected print was evicted");
                Check(pool.CountTier(2) == 800, "protected count " + pool.CountTier(2));
            });

            Case("eviction order: small animals, then other, then oldest protected", () =>
            {
                var pool = new RM_TrackPool(50, 50, 6);
                pool.Write(0, 0, Human, 0);        // protected, oldest
                pool.Write(1, 1, MediumAnimal, 0); // tier 1
                pool.Write(2, 2, SmallAnimal, 0);  // tier 0
                pool.Write(3, 3, Human, 0);
                pool.Write(4, 4, MediumAnimal, 0);
                pool.Write(5, 5, SmallAnimal, 0);
                int e1 = pool.Write(10, 10, Human, 0);
                int e2 = pool.Write(11, 11, Human, 0);
                int e3 = pool.Write(12, 12, Human, 0);
                int e4 = pool.Write(13, 13, Human, 0);
                int e5 = pool.Write(14, 14, Human, 0);
                Check(e1 == 2 && e2 == 5, "small animals not first: " + e1 + "," + e2);
                Check(e3 == 1 && e4 == 4, "tier-1 not next, oldest first: " + e3 + "," + e4);
                Check(e5 == 0, "oldest protected not last resort: " + e5);
                Check(pool.Has(3) && pool.Count == 6, "recent humanlike lost");
            });

            Case("re-step overwrites in place and becomes newest; stale queue stays bounded", () =>
            {
                var pool = new RM_TrackPool(50, 50, 100);
                pool.Write(7, 1, SmallAnimal, 0);
                pool.Write(7, 2, Human, 4);
                Check(pool.Count == 1, "overwrite added a record");
                Check(pool.TryGet(7, out RM_TrackRecord r) && r.tick == 2 && r.style == 4 && r.Source == RM_TrackSource.Humanlike, "overwrite lost");
                for (int i = 0; i < 100000; i++) pool.Write(i % 20, i, i % 2 == 0 ? SmallAnimal : Human, 0);
                Check(pool.Count == 20, "count " + pool.Count);
                Check(pool.QueuedEntries <= 2 * pool.Capacity + 64 + 1, "queue grew unbounded: " + pool.QueuedEntries);
                // Re-stepping refreshes age: cell 0 written last as tier-0 must not go before an older tier-0.
                var p2 = new RM_TrackPool(10, 10, 2);
                p2.Write(0, 0, SmallAnimal, 0);
                p2.Write(1, 1, SmallAnimal, 0);
                p2.Write(0, 2, SmallAnimal, 0);
                int ev = p2.Write(2, 3, SmallAnimal, 0);
                Check(ev == 1, "re-stepped cell aged wrong, evicted " + ev);
            });

            Case("ClearCell / ClearRect / ClearAll", () =>
            {
                var pool = new RM_TrackPool(20, 20, 400);
                for (int i = 0; i < 400; i++) pool.Write(i, i, MediumAnimal, 0);
                Check(pool.Clear(pool.CellIndex(3, 3)) && !pool.Has(pool.CellIndex(3, 3)), "ClearCell");
                Check(!pool.Clear(pool.CellIndex(3, 3)), "double clear reported true");
                var seen = new List<int>();
                int n = pool.ClearRect(-5, -5, 4, 4, seen.Add);
                Check(n == 24 && seen.Count == 24, "ClearRect cleared " + n);
                Check(pool.Count == 400 - 25, "count " + pool.Count);
                // Freed slots are reusable without evicting.
                for (int i = 0; i < 25; i++) Check(pool.Write(pool.CellIndex(i % 5, i / 5), 1000 + i, Human, 0) == -1, "evicted while slots were free");
                pool.ClearAll();
                Check(pool.Count == 0 && pool.QueuedEntries == 0, "ClearAll");
            });

            Case("resize down evicts by the rule; up keeps everything", () =>
            {
                var pool = new RM_TrackPool(100, 100, 3000);
                for (int i = 0; i < 100; i++) pool.Write(i, i, Human, 0);
                for (int i = 100; i < 3000; i++) pool.Write(i, i, SmallAnimal, 0);
                pool.Resize(1000);
                Check(pool.Count == 1000 && pool.Capacity == 1000, "count " + pool.Count);
                Check(Enumerable.Range(0, 100).All(pool.Has), "resize evicted a humanlike");
                Check(pool.Has(2999) && !pool.Has(100), "resize kept old small prints over new");
                pool.Resize(5000);
                Check(pool.Count == 1000, "resize up lost records");
            });

            Case("shrink below the protected count keeps the newest protected, not later low-tier prints", () =>
            {
                var pool = new RM_TrackPool(100, 100, 3000);
                for (int i = 0; i < 100; i++) pool.Write(i, i, Human, 0);
                for (int i = 100; i < 3000; i++) pool.Write(i, i, SmallAnimal, 0);
                byte[] a = pool.ToBytes();
                pool.Resize(50);
                Check(pool.Count == 50 && Enumerable.Range(50, 50).All(pool.Has), "resize dropped humanlike prints for small ones");
                RM_TrackPool loaded = RM_TrackPool.FromBytes(a, 100, 100, 50, out string err);
                Check(loaded != null && loaded.Count == 50 && Enumerable.Range(50, 50).All(loaded.Has), "capped load dropped humanlike prints: " + err);
                var one = new RM_TrackPool(10, 10, 5);
                one.Write(1, 1, Human, 0);
                one.Write(2, 2, SmallAnimal, 0);
                one.Resize(1);
                Check(one.Has(1) && !one.Has(2), "cap 1 kept the small animal over the humanlike");
            });

            Case("downwind sweep order: upwind edge first, every cell once, deterministic", () =>
            {
                int[] east = RM_TrackPool.SweepOrder(30, 20, 90f);
                Check(east.Length == 600 && east.Distinct().Count() == 600, "not every cell once");
                Check(Enumerable.Range(0, 20).All(k => east[k] % 30 == 0), "wind toward east must start at x=0");
                Check(Enumerable.Range(580, 20).All(k => east[k] % 30 == 29), "wind toward east must end at x=29");
                int[] south = RM_TrackPool.SweepOrder(30, 20, 180f);
                Check(Enumerable.Range(0, 30).All(k => south[k] / 30 == 19), "wind toward south must start at the north edge");
                int[] diag = RM_TrackPool.SweepOrder(30, 20, 45f);
                Check(diag[0] == 0 && diag[599] == 599, "wind toward NE must run SW corner -> NE corner");
                Check(RM_TrackPool.SweepOrder(30, 20, 45f).SequenceEqual(diag), "sweep order not deterministic");
                // Monotone projection along the order.
                double rad = 45 * Math.PI / 180;
                double prev = double.MinValue;
                foreach (int c in diag)
                {
                    double p = Math.Round((c % 30) * Math.Sin(rad) + (c / 30) * Math.Cos(rad), 6);
                    Check(p >= prev, "projection went backwards");
                    prev = p;
                }
            });

            Case("criterion 3: save -> load -> save is byte-identical (after evictions, clears, overwrites)", () =>
            {
                var pool = new RM_TrackPool(120, 90, 2000);
                var rng = new Random(12345);
                byte[] kinds = { SmallAnimal, MediumAnimal, Human, LargeAnimal };
                for (int i = 0; i < 9000; i++)
                {
                    pool.Write(rng.Next(120 * 90), i, kinds[rng.Next(4)], (ushort)rng.Next(5));
                    if (i % 97 == 0) pool.Clear(rng.Next(120 * 90));
                }
                byte[] a = pool.ToBytes();
                RM_TrackPool loaded = RM_TrackPool.FromBytes(a, 120, 90, 0, out string err);
                Check(loaded != null, "load failed: " + err);
                byte[] b = loaded.ToBytes();
                Check(a.SequenceEqual(b), "bytes differ: " + a.Length + " vs " + b.Length);
                Check(loaded.Count == pool.Count && loaded.Capacity == pool.Capacity, "count/capacity differ");
                // Byte equality alone would pass a format that drops a field on BOTH saves.
                List<RM_TrackRecord> ra = pool.RecordsOldestFirst(), rb = loaded.RecordsOldestFirst();
                for (int i = 0; i < ra.Count; i++)
                {
                    Check(ra[i].cell == rb[i].cell && ra[i].tick == rb[i].tick && ra[i].bits == rb[i].bits && ra[i].style == rb[i].style,
                        "record " + i + " changed in the round trip");
                }
                Check(ra.Any(r => r.style != 0), "test data has no non-zero style (probe would be blind)");
                // And the loaded pool evicts the same cell next.
                int e1 = pool.Write(120 * 90 - 1, 99999, Human, 0);
                int e2 = loaded.Write(120 * 90 - 1, 99999, Human, 0);
                Check(e1 == e2, "eviction order not restored: " + e1 + " vs " + e2);
                Check(pool.ToBytes().SequenceEqual(loaded.ToBytes()), "diverged after one more write");
            });

            Case("load refuses a wrong-size map and junk without throwing", () =>
            {
                var pool = new RM_TrackPool(10, 10, 50);
                pool.Write(5, 5, Human, 0);
                byte[] a = pool.ToBytes();
                Check(RM_TrackPool.FromBytes(a, 11, 10, 0, out string e1) == null && e1 != null, "accepted wrong size");
                Check(RM_TrackPool.FromBytes(new byte[3], 10, 10, 0, out string e2) == null && e2 != null, "accepted junk");
                Check(RM_TrackPool.FromBytes(a.Take(a.Length - 4).ToArray(), 10, 10, 0, out string e3) == null && e3 != null, "accepted truncated");
                RM_TrackPool capped = RM_TrackPool.FromBytes(a, 10, 10, 1, out string e4);
                Check(capped != null && capped.Capacity == 1 && capped.Count == 1, "capacity override");
            });

            Case("no Thing is ever held: the pool's fields are value arrays only", () =>
            {
                foreach (FieldInfo f in typeof(RM_TrackPool).GetFields(BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public))
                {
                    Type t = f.FieldType;
                    bool ok = t.IsPrimitive || (t.IsArray && t.GetElementType().IsPrimitive) || t == typeof(Queue<long>[]);
                    Check(ok, "field " + f.Name + " is " + t.Name);
                }
            });

            Case("performance: 200,000 steps on a full 250x250 pool", () =>
            {
                var pool = new RM_TrackPool(250, 250, RM_TrackPool.DefaultCapacity);
                var rng = new Random(7);
                byte[] kinds = { SmallAnimal, MediumAnimal, Human, LargeAnimal };
                var sw = System.Diagnostics.Stopwatch.StartNew();
                for (int i = 0; i < 200000; i++) pool.Write(rng.Next(62500), i, kinds[rng.Next(4)], 0);
                sw.Stop();
                Check(pool.Count == 6000, "count " + pool.Count);
                Check(sw.ElapsedMilliseconds < 3000, "too slow: " + sw.ElapsedMilliseconds + " ms");
            });

            Case("lay: the lit tile follows the sun for every heading, foot and sun (worst error printed)", () =>
            {
                var feet = new RM_TrackFoot[RM_TrackLay.MaxFeet];
                float worst = 0f, worstTrough = 0f; int read = 0;
                foreach (RM_TrackKind k in new[] { RM_TrackKind.Human, RM_TrackKind.Animal, RM_TrackKind.Large, RM_TrackKind.Drag })
                for (int dir = 0; dir < 8; dir++)
                for (int sun = -720; sun <= 720; sun += 7)
                for (int s = 0; s < 6; s++)
                {
                    int x = 20 + s, z = 30 + s / 2;
                    int n = RM_TrackLay.Feet(k, z * 250 + x, x, z, dir, -1, 0, 0.6f, 1000 + s * 41, sun, feet);
                    for (int i = 0; i < n; i++)
                    {
                        // turn the tile's light back into the world: mirrored prints see it mirrored, a trough is turned back to front and its tiles stand half a step apart
                        float world = k == RM_TrackKind.Drag ? feet[i].angle + (feet[i].mirror ? 180f : 0f) + feet[i].sun * RM_TrackLay.SunStep * 0.5f : feet[i].angle + (feet[i].mirror ? -1f : 1f) * feet[i].sun * RM_TrackLay.SunStep;
                        float e = Math.Abs((float)Math.IEEERemainder(world - sun, 360.0));
                        if (k == RM_TrackKind.Drag) worstTrough = Math.Max(worstTrough, e); else worst = Math.Max(worst, e);
                        read++;
                    }
                }
                Console.WriteLine("      light error worst " + worst + " deg, limit 11.25 (half a step); troughs " + worstTrough + ", limit 5.63; read " + read);
                Check(worst <= 11.26f && worstTrough <= 5.63f, "light off by " + worst + ", troughs " + worstTrough);
            });

            Case("lay: feet stay near their cell, left lies left, right lies right, repeat gives the same", () =>
            {
                var a = new RM_TrackFoot[RM_TrackLay.MaxFeet]; var b = new RM_TrackFoot[RM_TrackLay.MaxFeet];
                float worst = 0f, narrow = 9f; int read = 0;
                foreach (RM_TrackKind k in new[] { RM_TrackKind.Human, RM_TrackKind.Animal, RM_TrackKind.Large })
                foreach (float size in new[] { 0.36f, 0.6f, 0.9f, 1.32f })
                for (int dir = 0; dir < 8; dir++)
                for (int s = 0; s < 400; s++)
                {
                    int x = s % 20, z = s / 20, cell = z * 250 + x, tick = s * 977;
                    int n = RM_TrackLay.Feet(k, cell, x, z, dir, -1, 0, size, tick, 310f, a);
                    RM_TrackLay.Feet(k, cell, x, z, dir, -1, 0, size, tick, 310f, b);
                    double r = dir * Math.PI / 4;
                    for (int i = 0; i < n; i++)
                    {
                        Check(a[i].dx == b[i].dx && a[i].dz == b[i].dz && a[i].angle == b[i].angle && a[i].sun == b[i].sun, "not repeatable");
                        float across = (float)(a[i].dx * Math.Cos(r) - a[i].dz * Math.Sin(r)) * (a[i].mirror ? 1f : -1f);
                        narrow = Math.Min(narrow, across / size);
                        worst = Math.Max(worst, (float)Math.Sqrt(a[i].dx * a[i].dx + a[i].dz * a[i].dz));
                        read++;
                    }
                }
                Console.WriteLine("      farthest foot " + worst + " cells, limit 0.71 (the cell's corner); least side offset " + narrow + " sizes, limit 0; read " + read);
                Check(worst < 0.71f, "a foot " + worst + " cells away");
                Check(narrow > 0f, "a left foot on the right side");
            });

            Case("lay: along real trails every foot faces the walker's way, stands across his line, and feet alternate at one stride", () =>
            {
                var rng = new Random(11); var ft = new RM_TrackFoot[RM_TrackLay.MaxFeet]; var tmp = new RM_TrackFoot[RM_TrackLay.MaxFeet];
                foreach (RM_TrackKind k in new[] { RM_TrackKind.Human, RM_TrackKind.Animal, RM_TrackKind.Large })
                {
                    float size = k == RM_TrackKind.Large ? 0.9f : 0.6f;
                    float worstFace = 0f, leastSide = 9f, longest = 0f, shortest = 9f, worstTurn = 0f; int same = 0, read = 0; var headings = new HashSet<int>();
                    for (int trail = 0; trail < 400; trail++)
                    {
                        // a path that never turns more than 45 degrees a cell and never crosses itself
                        var pool = new RM_TrackPool(250, 250, 6000); int x = 125, z = 125, d = trail % 8, tick = 1000 + trail; var at = new List<int[]>();
                        for (int s = 0; s < 40; s++)
                        {
                            if (s > 0 && trail >= 8 && rng.Next(3) == 0) d = (d + (rng.Next(2) == 0 ? 1 : 7)) & 7;
                            x += RM_TrackLay.StepX(d); z += RM_TrackLay.StepZ(d); if (pool.Has(z * 250 + x)) break;
                            pool.Write(z * 250 + x, tick += 40, RM_TrackPool.PackBits(d, RM_TrackSize.Medium, RM_TrackSource.Humanlike, false), 3); at.Add(new[] { x, z, d });
                        }
                        RM_TrackFoot last = default(RM_TrackFoot); bool any = false; float lx = 0, lz = 0;
                        for (int s = 0; s < at.Count; s++)
                        {
                            x = at[s][0]; z = at[s][1]; d = at[s][2]; pool.TryGet(z * 250 + x, out RM_TrackRecord rec);
                            RM_TrackLay.Link(pool, rec, x, z, out int next, out int run);
                            bool more = s + 1 < at.Count; int want = more ? at[s + 1][2] : -1;
                            if (next != want) { bool close = false; for (int q = 0; q < at.Count; q++) if (q != s && q != s + 1 && Math.Abs(at[q][0] - x) < 2 && Math.Abs(at[q][1] - z) < 2 && Math.Abs(q - s) > 1) close = true; Check(close, "next " + next + " want " + want); if (close) break; }
                            headings.Add(d);
                            int n = RM_TrackLay.Feet(k, rec.cell, x, z, d, next, run, size, rec.tick, 310f, ft);
                            int each = k == RM_TrackKind.Human ? 1 : 2;      // the fore foot stands for the step; its hind foot is read in the next case
                            for (int i = 0; i < n; i += each)
                            {
                                RM_TrackFoot f = ft[i]; read++;
                                double outDir = next < 0 ? d : d + Math.IEEERemainder(next - d, 8);
                                double lo = Math.Min(d, outDir) * 45, hi = Math.Max(d, outDir) * 45, a = (lo + hi) / 2 + Math.IEEERemainder(f.angle - (lo + hi) / 2, 360);
                                worstFace = Math.Max(worstFace, (float)Math.Max(lo - a, a - hi));
                                // his line, walked in 200 small pieces and straight on past both ends; the foot's nearest point on it
                                float ex = RM_TrackLay.StepX(next < 0 ? d : next), ez = RM_TrackLay.StepZ(next < 0 ? d : next), ix = RM_TrackLay.StepX(d), iz = RM_TrackLay.StepZ(d);
                                float mx = 0, mz = 0, hx = 0, hz = 0, hn = 1, near = 1e9f;
                                for (int q = -60; q <= 260; q++)
                                {
                                    float t = Math.Max(0f, Math.Min(1f, q / 200f)), over = q / 200f - t;
                                    float gx = (1 - t) * ix + t * ex, gz = (1 - t) * iz + t * ez;
                                    float cx = t * t / 2 * ex - (1 - t) * (1 - t) / 2 * ix + gx * over, cz = t * t / 2 * ez - (1 - t) * (1 - t) / 2 * iz + gz * over;
                                    float far = (f.dx - cx) * (f.dx - cx) + (f.dz - cz) * (f.dz - cz);
                                    if (far < near) { near = far; mx = cx; mz = cz; hx = gx; hz = gz; hn = (float)Math.Sqrt(gx * gx + gz * gz); }
                                }
                                float across = ((f.dx - mx) * hz - (f.dz - mz) * hx) / hn * (f.mirror ? 1 : -1);
                                leastSide = Math.Min(leastSide, across / size);
                                float wx = x + mx, wz = z + mz;
                                if (any)
                                {
                                    if (f.mirror == last.mirror) same++;
                                    float stride = (float)Math.Sqrt((wx - lx) * (wx - lx) + (wz - lz) * (wz - lz));
                                    longest = Math.Max(longest, stride); shortest = Math.Min(shortest, stride);
                                    worstTurn = Math.Max(worstTurn, (float)Math.Abs(Math.IEEERemainder(f.angle - (f.mirror ? 1 : -1) * 0 - last.angle, 360)));
                                }
                                last = f; lx = wx; lz = wz; any = true;
                            }
                        }
                    }
                    float strideLimit = k == RM_TrackKind.Large ? 1.42f : 0.71f;
                    Console.WriteLine("      " + k + ": off the walker's way worst " + worstFace + " deg (limit 13: splay + wobble); least side offset " + leastSide + " sizes (limit 0.05); stride " + shortest + " to " + longest
                        + " cells (limit " + strideLimit + "); two feet of one side in turn " + same + " (limit 0); biggest turn between steps " + worstTurn + " deg; headings " + headings.Count + "; read " + read);
                    Check(worstFace <= 13.01f, k + " faces " + worstFace + " off"); Check(leastSide > 0.05f, k + " side " + leastSide);
                    Check(same == 0, k + " repeats a side " + same); Check(longest <= strideLimit, k + " stride " + longest); Check(shortest >= 0.28f, k + " two steps on one spot " + shortest); Check(headings.Count == 8 && read > 5000, "too few read");
                }
            });

            Case("lay: four-legged: each step is a fore foot and, behind it on the same side, a hind foot with its own picture", () =>
            {
                var ft = new RM_TrackFoot[RM_TrackLay.MaxFeet];
                foreach (RM_TrackKind k in new[] { RM_TrackKind.Animal, RM_TrackKind.Large })
                foreach (float size in new[] { 0.36f, 0.6f, 0.9f, 1.32f })
                {
                    float least = 9f, most = 0f; int read = 0; var pictures = new HashSet<int>();
                    for (int dir = 0; dir < 8; dir++)
                    for (int s = 0; s < 200; s++)
                    {
                        int n = RM_TrackLay.Feet(k, s * 251, s, s, dir, dir, s % 5, size, 977 * s, 310f, ft);
                        Check(n % 2 == 0 && n > 0, "feet " + n);
                        double r = dir * Math.PI / 4;
                        for (int i = 0; i < n; i += 2)
                        {
                            float behind = (float)((ft[i].dx - ft[i + 1].dx) * Math.Sin(r) + (ft[i].dz - ft[i + 1].dz) * Math.Cos(r));
                            least = Math.Min(least, behind / size); most = Math.Max(most, behind); read++;
                            Check(ft[i].mirror == ft[i + 1].mirror, "hind foot on the other side");
                            Check(ft[i].variant < 2 && ft[i + 1].variant >= 2, "fore and hind pictures mixed");
                            pictures.Add(ft[i].variant); pictures.Add(ft[i + 1].variant);
                        }
                    }
                    Console.WriteLine("      " + k + " size " + size + ": hind foot behind by " + least + " sizes at least (limit 0.15), " + most + " cells at most; pictures " + pictures.Count + " of 4; read " + read);
                    Check(least > 0.15f, k + " hind foot on the fore foot"); Check(pictures.Count == 4, "a picture is never used");
                }
            });

            Case("lay: a trough is one smooth curve, and a walker's cell on it does not cut it", () =>
            {
                var ft = new RM_TrackFoot[RM_TrackLay.MaxFeet];
                float bend = 0f, gap = 0f, wall = 0f, moved = 0f, longest = 0f, least = 9f; int read = 0, crossed = 0;
                for (int first = 0; first < 8; first++)
                for (int s = 0; s < 300; s++)
                {
                    // a crawl of 9 cells that turns by at most one of the eight headings a cell
                    var pool = new RM_TrackPool(40, 40, 2000); var rng = new Random(first * 1000 + s);
                    int x = 20, z = 20, d = first, tick = 1000; var way = new List<int[]>(); var used = new HashSet<int>();
                    for (int i = 0; i < 9; i++)
                    {
                        if (i > 0) d = (d + rng.Next(3) - 1) & 7;
                        x += RM_TrackLay.StepX(d); z += RM_TrackLay.StepZ(d); tick += 200;
                        if (!used.Add(pool.CellIndex(x, z))) break;
                        pool.Write(pool.CellIndex(x, z), tick, RM_TrackPool.PackBits(d, RM_TrackSize.Medium, RM_TrackSource.Humanlike, true), 3); way.Add(new[] { x, z, d });
                    }
                    if (way.Count < 9) continue;
                    List<float[]> Lay()
                    {
                        var all = new List<float[]>();
                        foreach (var w in way)
                        {
                            pool.TryGet(pool.CellIndex(w[0], w[1]), out RM_TrackRecord r); int dir = r.Direction, next, run;
                            if (r.Drag) RM_TrackLay.Link(pool, r, w[0], w[1], out next, out run);
                            else { Check(RM_TrackLay.Crossed(pool, w[0], w[1], out _, out dir, out next), "the crossed trough is lost"); crossed++; }
                            int n = RM_TrackLay.Feet(RM_TrackKind.Drag, r.cell, w[0], w[1], dir, next, 0, 0.6f, r.tick, 310f, ft);
                            for (int i = 0; i < n; i++) all.Add(new[] { w[0] + ft[i].dx, w[1] + ft[i].dz, ft[i].angle, ft[i].length / RM_TrackLay.Span, ft[i].turn });
                        }
                        return all;
                    }
                    var whole = Lay();
                    for (int i = 1; i < whole.Count; i++)
                    {
                        float[] a = whole[i - 1], b = whole[i];
                        double ra = a[2] * Math.PI / 180, rb = b[2] * Math.PI / 180;
                        float turn = Math.Abs(((b[2] - a[2]) % 360 + 540) % 360 - 180); bend = Math.Max(bend, turn);
                        double ex = a[0] + Math.Sin(ra) * a[3] / 2 - b[0] + Math.Sin(rb) * b[3] / 2, ez = a[1] + Math.Cos(ra) * a[3] / 2 - b[1] + Math.Cos(rb) * b[3] / 2;
                        gap = Math.Max(gap, (float)Math.Sqrt(ex * ex + ez * ez)); longest = Math.Max(longest, b[3]);
                        // the same at the trough's two outer edges, a quarter cell either side: the wedge must close them
                        double ta = ra + a[4] * Math.PI / 360, tb = rb - b[4] * Math.PI / 360;
                        foreach (double w in new[] { -.25, .25 })
                        {
                            double wx = ex + w * (Math.Cos(ta) - Math.Cos(tb)), wz = ez - w * (Math.Sin(ta) - Math.Sin(tb));
                            wall = Math.Max(wall, (float)Math.Sqrt(wx * wx + wz * wz));
                        }
                        least = Math.Min(least, b[3]); read++;
                    }
                    var mid = way[4];      // a later walker steps on the fifth cell
                    pool.Write(pool.CellIndex(mid[0], mid[1]), tick + 5000, RM_TrackPool.PackBits((mid[2] + 2) & 7, RM_TrackSize.Medium, RM_TrackSource.Humanlike, false), 1);
                    var cut = Lay(); Check(cut.Count == whole.Count, "pieces lost");
                    for (int i = 0; i < cut.Count; i++) moved = Math.Max(moved, Math.Abs(cut[i][0] - whole[i][0]) + Math.Abs(cut[i][1] - whole[i][1]) + Math.Abs(cut[i][2] - whole[i][2]));
                }
                Console.WriteLine("      sharpest corner " + bend + " deg (limit 12); widest gap between pieces " + gap + " cells, at its edges " + wall + " (limit 0.02 both); piece " + least + " to " + longest + " cells; a crossing moves it by " + moved + " (limit 0); joints read " + read + ", crossings " + crossed);
                Check(bend <= 12f, "corner " + bend); Check(gap < 0.02f, "gap " + gap); Check(wall < 0.02f, "edge gap " + wall); Check(moved == 0f, "moved " + moved); Check(read > 5000 && crossed > 500, "too few read");
            });

            Case("lay: a foot in a trough is known as one, a foot beside it is not", () =>
            {
                int read = 0, inside = 0;
                foreach (var (kind, sole, broad) in new[] { (RM_TrackKind.Human, .36f, .34f), (RM_TrackKind.Animal, .228f, .64f), (RM_TrackKind.Large, .423f, .505f) })
                {
                    float nearest = 9f, farthest = 0f;
                    for (int d = 0; d < 360; d += 15) for (int a = 0; a < 360; a += 15) for (int s = -60; s <= 60; s += 1) for (int l = -1; l <= 1; l++)
                    {
                        double r = d * Math.PI / 180; float side = s / 100f, on = l * .1f;
                        var piece = new RM_TrackFoot { angle = d, width = RM_TrackLay.Span, length = .25f * RM_TrackLay.Span };
                        var foot = new RM_TrackFoot { angle = a, width = sole * RM_TrackLay.Span, length = sole * RM_TrackLay.Span,
                            dx = (float)(Math.Cos(r) * side + Math.Sin(r) * on), dz = (float)(-Math.Sin(r) * side + Math.Cos(r) * on) };
                        bool hit = RM_TrackLay.InTrough(kind, foot, piece); read++;
                        if (hit) { inside++; farthest = Math.Max(farthest, Math.Abs(side)); } else nearest = Math.Min(nearest, Math.Abs(side));
                    }
                    // the print's marks reach broad to the side and .64 to the ends: it must count as soon as its side can touch the rim's crest, and never beyond its ends' reach
                    float lo = .19f + broad * sole, hi = .19f + .64f * sole + .01f;
                    Console.WriteLine("      " + kind + ": nearest called outside " + nearest + " (limit " + lo + "), farthest called inside " + farthest + " (limit " + hi + ")");
                    Check(nearest >= lo - .001f, "missed at " + nearest); Check(farthest <= hi, "too far " + farthest);
                }
                Console.WriteLine("      read " + read + ", inside " + inside);
                Check(read > 100000 && inside > 10000, "too few read");
            });

            Case("lay: a foot in a trough has the darkest tone of the same foot on open ground, at every age and opacity", () =>
            {
                float worst = 0f; int read = 0;
                float[][] shade = { new[] { 44f, 36f, 34f }, new[] { 68f, 86f, 118f } }, ground = { new[] { 196f, 170f, 125f }, new[] { 235f, 240f, 248f } };
                float[,] most = { { .961f, .659f }, { .969f, .839f } };      // greatest dark alpha on the ordinary boot sheets, read from the pictures
                for (int g = 0; g < 2; g++) for (int age = 0; age < 4; age++) for (int o = 0; o <= 20; o++)
                {
                    RM_TrackLay.SunkTint(g == 1, age, o / 20f, out float r, out float gr, out float b);
                    float[] tint = { r, gr, b };
                    for (int c = 0; c < 3; c++)
                    {
                        float al = most[g, age / 2] * o / 20f * RM_TrackLay.AgeOpacity[age], own = 1f - al + al * shade[g][c] / ground[g][c];
                        Check(tint[c] >= own - .001f, "darker than the print itself: " + tint[c] + " < " + own);
                        worst = Math.Max(worst, tint[c] - own); read++;
                    }
                }
                Console.WriteLine("      lighter than the print's darkest by at most " + worst + " (limit .04), read " + read);
                Check(worst <= .04f, "too light " + worst);
            });

            Case("lay: only the shared prints become relief; tiles cover the atlas once", () =>
            {
                Check(RM_TrackLay.KindOf("Things/Tracks/RM_TrackPrint_Human") == RM_TrackKind.Human, "human");
                Check(RM_TrackLay.KindOf("Things/Tracks/RM_SandWake") == RM_TrackKind.None, "a biome's own sprite must stay");
                Check(RM_TrackLay.KindOf(null) == RM_TrackKind.None, "null");
                var seen = new HashSet<string>();
                for (int v = 0; v < RM_TrackLay.Variants; v++) for (int k = 0; k < 16; k++)
                {
                    RM_TrackLay.Tile(k, v, out float u0, out float v0, out float u1, out float v1);
                    Check(u0 >= 0 && v0 >= 0 && u1 <= 1 && v1 <= 1 && u1 > u0 && v1 > v0, "tile outside");
                    Check(seen.Add(u0 + "," + v0), "two suns share a tile");
                }
            });

            Case("age: hourly checks redraw each print exactly at its three steps", () =>
            {
                var pool = new RM_TrackPool(50, 50, 100);
                for (int i = 0; i < 90; i++) pool.Write(i * 7, i * 313, Human, 0);
                pool.Clear(7);
                var hits = new Dictionary<int, int>();
                for (int now = 30000; now <= 400000; now += 2500)
                    pool.AgedBetween(now - 2500, now, c => { hits.TryGetValue(c, out int h); hits[c] = h + 1; });
                Check(!hits.ContainsKey(7), "a cleared cell was redrawn");
                int before = 0;     // prints already past the first step at 27500 were stepped before the loop
                for (int i = 0; i < 90; i++) if (i != 1)
                {
                    int want = RM_TrackLay.AgeStep(27500 - i * 313) == 0 ? 3 : 2;
                    if (want == 2) before++;
                    Check(hits[i * 7] == want, "cell " + i * 7 + " redrawn " + hits[i * 7] + ", want " + want);
                }
                Console.WriteLine("      89 prints, " + before + " started one step old");
            });

            RollTests.Run(Case);

            if (Environment.GetEnvironmentVariable("RM_TRACK_DUMP") == "1" || (Environment.GetCommandLineArgs().Length > 1 && Environment.GetCommandLineArgs()[1] == "dump"))
            {
                var ft = new RM_TrackFoot[RM_TrackLay.MaxFeet]; var inv = System.Globalization.CultureInfo.InvariantCulture;
                for (int s = 0; s < 64; s++)
                {
                    int x = 3 + s, z = 9 + s % 5; var k = (RM_TrackKind)(s % 4);
                    int n = RM_TrackLay.Feet(k, z * 250 + x, x, z, s % 8, s % 3 == 0 ? -1 : (s + s % 5 + 6) % 8, s % 4, 0.9f, 1000 + 41 * s, 310.5f, ft);
                    for (int i = 0; i < n; i++)
                        Console.WriteLine(string.Format(inv, "DUMP {0} {1:F4} {2:F4} {3:F4} {4:F4} {5:F3} {6} {7} {8} {9:F3}", s, x + .5f + ft[i].dx, z + .5f + ft[i].dz,
                            ft[i].width, ft[i].length, ft[i].angle, ft[i].mirror ? 1 : 0, ft[i].sun, ft[i].variant, ft[i].turn));
                }
            }

            foreach (string p in Pass) Console.WriteLine("PASS  " + p);
            foreach (string f in Fail) Console.WriteLine("FAIL  " + f);
            Console.WriteLine((Fail.Count == 0 ? "OK" : "FAILED") + " " + Pass.Count + "/" + (Pass.Count + Fail.Count));
            return Fail.Count == 0 ? 0 : 1;
        }
    }
}
