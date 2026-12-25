// What wheel tracks, treads, troughs and metal feet promise (RM_RollPool the store, RM_RollLay the shape and light).
using System;
using System.Collections.Generic;
using System.Linq;

namespace RimMandrake.CreatureBehaviors.SelfTest
{
    internal static class RollTests
    {
        private static readonly RM_GaitSpec[] Rolling =
        {
            Spec("2;1;0;0.3;0"), Spec("2;2;0.26;0.09;0"), Spec("2;3;0.62;0.15;0"), Spec("3;1;0;0.55;0"), Spec("3;1;0;1;0"),
            Spec("4;2;0.62;0.24;0"), Spec("4;2;1.2;0.45;0"), Spec("5;1;0;1.2;0"), Spec("6;1;0;0.46;0")
        };
        private static readonly RM_GaitSpec[] Stepping =
        {
            Spec("8;4;0.8;0.24;0.7"), Spec("8;3;0.6;0.13;0.45"), Spec("8;6;0.9;0.1;0.8"), Spec("9;2;0.3;0.2;0.3"), Spec("10;2;0.4;0.3;0.5")
        };

        private static RM_GaitSpec Spec(string key)
        {
            RM_GaitSpec s;
            if (!RM_GaitSpec.TryParse(key, out s)) throw new Exception("bad key " + key);
            return s;
        }

        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }

        private static List<RM_RollRecord> At(RM_RollPool p, int c)
        {
            var a = new RM_RollRecord[RM_RollPool.PerCell];
            return a.Take(p.At(c, a)).ToList();
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("rolls: two tracks that cross in a cell both stay whole", () =>
            {
                var p = new RM_RollPool(20, 20, 100);
                p.Write(45, 10, 0, 0, 1);
                p.Write(45, 20, 2, 2, 1);
                Check(At(p, 45).Count == 2, "a crossing lost a track");
                Check(At(p, 45)[0].inDir == 2, "the newest is not on top");
            });
            Case("rolls: the same line again, either way, wears one track", () =>
            {
                var p = new RM_RollPool(20, 20, 100);
                p.Write(45, 10, 0, 1, 1);
                p.Write(45, 20, 0, 1, 1);
                Check(At(p, 45).Count == 1 && At(p, 45)[0].tick == 20, "the second pass did not take the first one's place");
                p.Write(45, 30, 5, -1, 1);          // back by the side it left by ...
                Check(p.Leave(45, 4, 1), "no way out given");
                Check(At(p, 45).Count == 1 && At(p, 45)[0].tick == 30, "the way back lies beside the way there");
                p.Write(45, 40, 0, 1, 2);
                Check(At(p, 45).Count == 2, "another kind of body wiped the track");
                Check(p.Count == 2, "count " + p.Count);
            });
            Case("rolls: a cell keeps the newest three", () =>
            {
                var p = new RM_RollPool(20, 20, 100);
                for (int d = 0; d < 6; d++) p.Write(7, d, d, (d + 1) & 7, 1);
                Check(At(p, 7).Select(r => r.tick).SequenceEqual(new[] { 5, 4, 3 }), "kept " + string.Join(",", At(p, 7).Select(r => r.tick)));
                Check(p.Count == 3, "count " + p.Count);
            });
            Case("rolls: a track goes on over a cell's edge only while its next piece is there, either way round", () =>
            {
                var p = new RM_RollPool(10, 10, 40);
                p.Write(55, 1, 0, 2, 1); p.Write(56, 2, 2, 2, 1);              // east from 55 into 56
                Check(p.GoesOn(56, 2, 1) && p.GoesOn(55, 6, 1), "over the edge, seen from either side");
                p.Write(65, 3, 4, -1, 1);                                      // southward into 65 from 75
                Check(p.GoesOn(65, 4, 1) && !p.GoesOn(65, 4, 2) && !p.GoesOn(65, 2, 1), "kind and way");
                p.Write(66, 4, 2, 6, 1);                                       // went back west, out toward 65
                Check(p.GoesOn(66, 2, 1), "back over the same edge");
                p.Clear(56);
                Check(!p.GoesOn(56, 2, 1) && !p.GoesOn(-1, 2, 1), "a piece that is gone");
            });
            Case("rolls: a full store gives up its oldest and says which cell", () =>
            {
                var p = new RM_RollPool(50, 50, 16);
                for (int i = 0; i < 16; i++) Check(p.Write(i, i, 0, 0, 1) == -1, "evicted before it was full");
                Check(p.Write(100, 99, 0, 0, 1) == 0, "the oldest cell was not named");
                Check(!p.Any(0) && p.Any(1) && p.Any(100) && p.Count == 16, "the wrong record went");
                for (int i = 0; i < 5000; i++) p.Write(i % 2500, 100 + i, i % 8, (i + 1) % 8, (ushort)(i % 3));
                int seen = 0;
                for (int c = 0; c < 2500; c++) seen += At(p, c).Count;
                Check(p.Count == 16 && seen == 16, "count " + p.Count + ", found " + seen);
            });
            Case("rolls: a body that paces one beat all day costs the other tracks nothing", () =>
            {
                var p = new RM_RollPool(20, 20, 16);
                p.Write(0, 1, 0, 0, 1);
                for (int i = 0; i < 100; i++) Check(p.Write(5, 2 + i, 2, 2, 1) == -1, "pushed out a track with room to spare");
                Check(p.Any(0) && p.Count == 2, "the old track is gone, count " + p.Count);
                for (int i = 0; i < 14; i++) p.Write(100 + i, 200 + i, 0, 0, 1);
                Check(p.Count == 16 && p.Write(300, 300, 0, 0, 1) == 0, "full: not the oldest went");
            });
            Case("rolls: leaving closes only the open record of that kind", () =>
            {
                var p = new RM_RollPool(20, 20, 100);
                p.Write(3, 1, 0, -1, 1);
                p.Write(3, 2, 2, -1, 2);
                Check(p.Leave(3, 1, 1), "no open record found");
                Check(At(p, 3).Single(r => r.style == 1).outDir == 1 && At(p, 3).Single(r => r.style == 2).outDir == -1, "the wrong one was closed");
                Check(!p.Leave(3, 1, 1) && !p.Leave(4, 1, 1) && !p.Leave(-1, 1, 1), "closed a record that is not open");
            });
            Case("rolls: erased by cell, by rectangle and all", () =>
            {
                var p = new RM_RollPool(20, 20, 100);
                for (int i = 0; i < 60; i++) p.Write(i, i, 0, 0, 1);
                Check(p.Clear(5) && !p.Clear(5) && !p.Any(5), "a cell was not cleared");
                int told = 0;
                Check(p.ClearRect(-3, 1, 9, 1, _ => told++) == 10 && told == 10, "the rectangle");
                Check(p.Count == 49, "count " + p.Count);
                p.ClearAll();
                Check(p.Count == 0 && !p.Any(0), "something is left");
                p.Write(5, 1, 0, 0, 1);
                Check(p.Any(5) && p.Count == 1, "cannot write after a wipe");
            });
            Case("rolls: saved and read back the same, the newest still on top; a damaged save says so", () =>
            {
                var p = new RM_RollPool(20, 20, 40);
                var rnd = new Random(4);
                for (int i = 0; i < 300; i++) { p.Write(rnd.Next(400), i, rnd.Next(-1, 8), rnd.Next(-1, 8), (ushort)rnd.Next(5)); if (i % 7 == 0) p.Clear(rnd.Next(400)); }
                byte[] b = p.ToBytes();
                string err;
                RM_RollPool q = RM_RollPool.FromBytes(b, 20, 20, 40, out err);
                Check(q != null && q.Count == p.Count && q.ToBytes().SequenceEqual(b), "not the same: " + err);
                for (int c = 0; c < 400; c++) Check(At(p, c).SequenceEqual(At(q, c)), "cell " + c + " differs");
                Check(RM_RollPool.FromBytes(b, 21, 20, 40, out err) == null && err != null, "took a save of another map");
                Check(RM_RollPool.FromBytes(b.Take(b.Length - 5).ToArray(), 20, 20, 40, out err) == null && err != null, "took half a save");
                Check(RM_RollPool.FromBytes(new byte[0], 20, 20, 40, out err) == null && err != null, "took an empty save");
                p.Resize(16);
                Check(p.Count == 16 && p.Capacity == 16, "a smaller cap");
            });
            Case("rolls: only what grew an age step is redrawn", () =>
            {
                var p = new RM_RollPool(20, 20, 40);
                p.Write(1, 0, 0, 0, 1);
                p.Write(2, 9000, 0, 0, 1);
                var hit = new List<int>();
                p.AgedBetween(14000, 16000, RM_TrackLay.AgeStep, hit.Add);
                Check(hit.SequenceEqual(new[] { 1 }), "redrew " + string.Join(",", hit));
            });
            Case("gait: a key is read back as written", () =>
            {
                foreach (RM_GaitSpec s in Rolling.Concat(Stepping)) Check(Spec(s.Key).Equals(s), s.Key);
                RM_GaitSpec x;
                Check(!RM_GaitSpec.TryParse("", out x) && !RM_GaitSpec.TryParse(null, out x) && !RM_GaitSpec.TryParse("a;b", out x), "took nonsense");
            });
            Case("track: from cell to cell there is no gap and no step in tone", () =>
            {
                foreach (RM_GaitSpec s in Rolling)
                    for (int a = 0; a < 8; a++)
                        for (int turnIn = -2; turnIn <= 2; turnIn++)
                            for (int turnOut = -2; turnOut <= 2; turnOut++)
                            {
                                // one body: into a cell, out of it heading a, through the next
                                var v = new List<RM_RollVert>(); var t = new List<int>();
                                var lay = new RM_RollLay(v, t, -0.76f, 0.65f, false);
                                lay.Lay(s, 10, 10, (a - turnIn) & 7, a, 5, false, 0.7f);
                                int n = v.Count;
                                lay.Lay(s, 10 + RM_RollLay.StepX(a), 10 + RM_RollLay.StepZ(a), a, (a + turnOut) & 7, 9, false, 0.7f);
                                int bands = s.kind == RM_GaitKind.Wheels ? s.count : s.kind == RM_GaitKind.Treads ? 2 : 1;
                                int across = lay.CornersAcross(s);
                                for (int k = 0; k < bands; k++)
                                    for (int j = 0; j < across; j++)
                                    {
                                        RM_RollVert p = v[(k + 1) * n / bands - across + j], q = v[n + k * (v.Count - n) / bands + j];
                                        float gap = (float)Math.Sqrt((p.x - q.x) * (p.x - q.x) + (p.z - q.z) * (p.z - q.z));
                                        Check(gap < 0.01f, s.Key + " heading " + a + ": a gap of " + gap);
                                        Check(Math.Abs(p.a - q.a) <= (s.kind == RM_GaitKind.ManyLegs ? 64 : 26),       // the slope of a tiny pit at the edge of the cell
                                             s.Key + " heading " + a + " turns " + turnIn + "," + turnOut + ": the tone jumps from " + p.a + " to " + q.a);
                                    }
                            }
            });
            Case("track: every face looks up, whatever the bend, the kind or the sun", () =>
            {
                foreach (RM_GaitSpec s in Rolling.Concat(Stepping))
                    for (int i = -1; i < 8; i++)
                        for (int o = -1; o < 8; o++)
                        {
                            var v = new List<RM_RollVert>(); var t = new List<int>();
                            new RM_RollLay(v, t, 0.5f, 0.5f, false).Lay(s, 3, 4, i, o, 5, false, 0.7f);
                            float bad = 0f, all = 0f;
                            for (int k = 0; k < t.Count; k += 3)
                            {
                                RM_RollVert a = v[t[k]], b = v[t[k + 1]], c = v[t[k + 2]];
                                float area = (b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x);    // clockwise from above: below 0
                                if (a.a + b.a + c.a == 0) continue;
                                all += Math.Abs(area);
                                if (area > 0f) bad += area;
                            }
                            Check(bad <= 0.01f * all, s.Key + " in " + i + " out " + o + ": " + (100f * bad / all).ToString("F1") + "% looks down");
                        }
            });
            Case("track: no number is lost and nothing is black", () =>
            {
                foreach (bool snow in new[] { false, true })
                    foreach (RM_GaitSpec s in Rolling.Concat(Stepping))
                        for (int i = -1; i < 8; i++)
                            for (int o = -1; o < 8; o++)
                            {
                                var v = new List<RM_RollVert>(); var t = new List<int>();
                                new RM_RollLay(v, t, -0.76f, 0.65f, i == 3).Lay(s, 200, 131, i, o, 77, snow, 0.7f);
                                Check(t.All(x => x >= 0 && x < v.Count), "a corner that is not there");
                                foreach (RM_RollVert p in v)
                                {
                                    Check(Math.Abs(p.x - 200.5f) < 2.6f && Math.Abs(p.z - 131.5f) < 2.6f, s.Key + ": a corner at " + p.x + "," + p.z);
                                    Check(p.a <= 180, s.Key + ": darkness " + p.a + " of 255");
                                }
                                if (i < 0 && o < 0) Check(t.Count == 0, "a mark with no way in and no way out");
                            }
            });
            Case("track: the shadow lies on the sun's side of the groove, from any sun", () =>
            {
                foreach (RM_GaitSpec s in Rolling.Where(x => x.kind == RM_GaitKind.Ball || x.kind == RM_GaitKind.Slide || x.count == 1 && x.kind == RM_GaitKind.Wheels))
                    for (int k = 0; k < 16; k++)
                    {
                        double b = k * Math.PI / 8.0;
                        float lx = (float)Math.Sin(b), lz = (float)Math.Cos(b);     // the way the light travels
                        for (int d = 0; d < 8; d++)
                        {
                            double h = d * Math.PI / 4.0;
                            float rx = (float)Math.Cos(h), rz = -(float)Math.Sin(h), side = rx * lx + rz * lz;
                            if (Math.Abs(side) < 0.5f) continue;                    // the light runs along it: no shaded side
                            var v = new List<RM_RollVert>(); var t = new List<int>();
                            new RM_RollLay(v, t, lx, lz, false).Lay(s, 0, 0, d, d, 5, false, 0.7f);
                            float near = 0f, far = 0f;
                            foreach (RM_RollVert p in v)
                            {
                                float u = (p.x - 0.5f) * rx + (p.z - 0.5f) * rz;
                                if (Math.Abs(u) < 0.15f * s.width || Math.Abs(u) > 0.5f * s.width) continue;
                                float dark = p.r < 100 ? p.a : -p.a;
                                if (u * side < 0f) near += dark; else far += dark;  // the light comes from the side it travels away from
                            }
                            Check(near > far + 1f, s.Key + " heading " + d + ", sun " + k + ": the lit side is the dark one");
                        }
                    }
            });
            Case("track: a broad new track wipes the older one where it lies, over cell edges too, and never its own tail", () =>
            {
                RM_GaitSpec wide = Spec("5;1;0;1.2;0"), thin = Spec("2;1;0;0.15;0");
                Func<int, int, List<RM_RollVert>> lay = (wideTick, thinTick) =>
                {
                    var v = new List<RM_RollVert>(); var t = new List<int>(); var items = new List<RM_RollItem>();
                    for (int i = 0; i < 5; i++)
                    {
                        items.Add(new RM_RollItem { spec = wide, x = 5, z = 3 + i, inDir = 0, outDir = 0, tick = wideTick + i * 30, opacity = 0.7f });
                        items.Add(new RM_RollItem { spec = thin, x = 3 + i, z = 5, inDir = 2, outDir = 2, tick = thinTick + i * 30, opacity = 0.7f });
                    }
                    new RM_RollLay(v, t, -0.76f, 0.65f, false).LayAll(items);
                    return Faces(v, t);
                };
                List<RM_RollVert> over = lay(9000, 0), under = lay(0, 9000);
                Check(over.Count + 90 < under.Count, "nothing was wiped: " + over.Count + " against " + under.Count);
                var one = new List<RM_RollVert>(); var tt = new List<int>(); var walk = new List<RM_RollItem>();
                for (int i = 0; i < 6; i++) walk.Add(new RM_RollItem { spec = wide, x = 5, z = 3 + i, inDir = 0, outDir = 0, tick = i * 30, opacity = 0.7f });
                new RM_RollLay(one, tt, -0.76f, 0.65f, false).LayAll(walk);
                one = Faces(one, tt);
                var two = new List<RM_RollVert>(); tt.Clear();
                var single = new RM_RollLay(two, tt, -0.76f, 0.65f, false);
                foreach (RM_RollItem w in walk) single.Lay(w.spec, w.x, w.z, w.inDir, w.outDir, w.tick, false, 0.7f);
                Check(one.SequenceEqual(Faces(two, tt)), "a walk wiped its own tail");
            });
            Case("track: a body that stood still for hours goes on without a gap, whichever way it turns", () =>
            {
                foreach (RM_GaitSpec s in Rolling)
                    for (int turn = -2; turn <= 2; turn++)
                    {
                        Func<int, float> shown = pause =>
                        {
                            var v = new List<RM_RollVert>(); var t = new List<int>();
                            new RM_RollLay(v, t, -0.76f, 0.65f, false).LayAll(new List<RM_RollItem> {
                                new RM_RollItem { spec = s, x = 5, z = 5, inDir = 0, outDir = 0, tick = 0, opacity = 0.7f },
                                new RM_RollItem { spec = s, x = 5, z = 6, inDir = 0, outDir = (turn + 8) & 7, tick = pause, opacity = 0.7f } });
                            return Faces(v, t).Sum(p => (float)p.a);
                        };
                        Check(shown(30) == shown(9000), s.Key + " turning " + turn + ": the pause cut the track");
                    }
            });
            Case("track: when a newer track is wiped away, what it had cut comes back as a whole redraw would show it", () =>
            {
                RM_GaitSpec wide = Spec("5;1;0;1.2;0"); var cache = new RM_RollCache();
                var a = new RM_RollItem { spec = wide, x = 5, z = 5, inDir = 0, outDir = 0, tick = 0, opacity = 0.7f };
                var b = new RM_RollItem { spec = wide, x = 6, z = 5, inDir = 1, outDir = 1, tick = 9000, opacity = 0.7f };
                var v = new List<RM_RollVert>(); var t = new List<int>(); var lay = new RM_RollLay(v, t, -0.76f, 0.65f, false);
                lay.LayAll(new List<RM_RollItem> { a, b }, cache);
                v.Clear(); t.Clear(); lay.LayAll(new List<RM_RollItem> { a }, cache); var kept = Faces(v, t);
                v.Clear(); t.Clear(); lay.LayAll(new List<RM_RollItem> { a });
                Check(kept.SequenceEqual(Faces(v, t)), "the hole stayed");
            });
            Case("track: a redraw that keeps its marks shows what a whole redraw shows, and works out only what is near the step", () =>
            {
                var rnd = new Random(4); var all = new List<RM_RollItem>(); var cache = new RM_RollCache(); int most = 0;
                var kv = new List<RM_RollVert>(); var kt = new List<int>(); var keeping = new RM_RollLay(kv, kt, -0.76f, 0.65f, false);
                for (int step = 0; step < 160; step++)
                {
                    int d = rnd.Next(8);
                    all.Add(new RM_RollItem { spec = Rolling[step % Rolling.Length], x = rnd.Next(17), z = rnd.Next(17), inDir = d, outDir = (d + rnd.Next(3) + 7) & 7, tick = step * 700, opacity = 0.7f });
                    kv.Clear(); kt.Clear(); cache.made = 0;
                    keeping.LayAll(new List<RM_RollItem>(all), cache);
                    most = Math.Max(most, cache.made);
                    if (step % 20 != 19) continue;
                    var v = new List<RM_RollVert>(); var t = new List<int>();
                    new RM_RollLay(v, t, -0.76f, 0.65f, false).LayAll(new List<RM_RollItem>(all));
                    // the cuts come in another order, so an alpha may round by a step or two
                    float whole = Faces(v, t).Sum(p => (float)p.a), kept = Faces(kv, kt).Sum(p => (float)p.a);
                    Check(Math.Abs(whole - kept) < 0.01f * whole, "step " + step + " shows something else: " + whole + " against " + kept);
                }
                // itself, and the few old marks that its corners push out of the newest FullVerts
                Check(most <= 12, "one step worked out " + most + " marks");
                long w = RM_RollLay.Whole(all); RM_RollItem x = all[3]; x.outDir = (x.outDir + 1) & 7; all[3] = x;
                Check(RM_RollLay.Whole(all) != w, "a changed way out is not told");
            });
            Case("track: a trampled yard keeps to its budget, its newest marks whole and its oldest worn, none gone", () =>
            {
                RM_GaitSpec tread = Spec("4;2;1;0.38;0"); var all = new List<RM_RollItem>(); var rnd = new Random(8);
                for (int i = 0; i < 867; i++)
                {
                    int d = rnd.Next(8);
                    all.Add(new RM_RollItem { spec = tread, x = i % 17, z = i / 17 % 17, inDir = d, outDir = (d + rnd.Next(3) + 7) & 7, tick = i * 1600, opacity = 0.7f });
                }
                var v = new List<RM_RollVert>(); var t = new List<int>(); var lay = new RM_RollLay(v, t, -0.76f, 0.65f, false);
                var last = all[866]; last.x = 25; all[866] = last; lay.Lay(last.spec, last.x, last.z, last.inDir, last.outDir, last.tick, false, 0.7f);
                var newest = Faces(v, t); v.Clear(); t.Clear();
                lay.LayAll(all);
                var shown = Faces(v, t);
                Console.WriteLine("      867 tread marks in one section: " + v.Count + " corners");
                Check(v.Count < 150000, v.Count + " corners");
                Check(newest.SequenceEqual(shown.Skip(shown.Count - newest.Count)), "the newest mark is not whole");
                for (int i = 0; i < 289; i++) { float x0 = i % 17, z0 = i / 17; Check(v.Any(p => p.a > 0 && p.x > x0 && p.x < x0 + 1 && p.z > z0 && p.z < z0 + 1), "cell " + i + " is bare"); }
            });
            Case("track: a worn piece turns crisp before the crisp piece that it runs into, with no straight step between them", () =>
            {
                foreach (RM_GaitSpec s in Rolling) foreach (int way in new[] { 0, 2, 3 })
                {
                    var next = new RM_RollItem { spec = s, x = 5 + RM_RollLay.StepX(way), z = 5 + RM_RollLay.StepZ(way), inDir = way, outDir = way, tick = 60, opacity = 0.7f };
                    var worn = new RM_RollItem { spec = s, x = 5, z = 5, inDir = way, outDir = way, tick = 1, old = true, opacity = 0.7f };
                    double len = Math.Sqrt(RM_RollLay.StepX(way) * RM_RollLay.StepX(way) + RM_RollLay.StepZ(way) * RM_RollLay.StepZ(way));
                    Func<RM_RollVert, double> on = p => ((p.x - 5.5) * RM_RollLay.StepX(way) + (p.z - 5.5) * RM_RollLay.StepZ(way)) / len - 0.5 * len;
                    Func<List<RM_RollItem>, List<string>> edge = l =>
                    {
                        var v = new List<RM_RollVert>(); var t = new List<int>(); new RM_RollLay(v, t, -0.76f, 0.65f, false).LayAll(l);
                        return v.Where(p => p.a > 0 && Math.Abs(on(p)) < 0.001).Select(p => Math.Round(p.x, 3) + " " + Math.Round(p.z, 3) + " " + p.a).Distinct().OrderBy(q => q, StringComparer.Ordinal).ToList();
                    };
                    var crisp = edge(new List<RM_RollItem> { next }); var before = edge(new List<RM_RollItem> { worn, next });
                    Check(crisp.Count > 2 && crisp.SequenceEqual(before), s.Key + " way " + way + ": the worn piece meets the crisp one with a step");
                }
            });
            Case("track: a turn on the spot scuffs a ring; what stops ends round; the same bend is worked out once", () =>
            {
                foreach (RM_GaitSpec s in Rolling)
                {
                    var v = new List<RM_RollVert>(); var t = new List<int>();
                    var lay = new RM_RollLay(v, t, -0.76f, 0.65f, false);
                    lay.Lay(s, 1, 1, 0, 0, 1, false, 0.7f);
                    int straight = v.Count, kept = lay.BendsKept;
                    lay.Lay(s, 5, 9, 0, 0, 2, false, 0.7f);
                    Check(lay.BendsKept == kept && v.Count == 2 * straight, "a straight was worked out twice");
                    v.Clear(); t.Clear();
                    lay.Lay(s, 1, 1, 0, 3, 1, false, 0.7f);
                    float far = v.Where(p => p.a > 8).Max(p => p.z);
                    Check(far > 1.5f + 0.08f, s.Key + ": no ring past the turning point");
                }
            });
        }

        /// <summary>The corners of every face that shows, in drawing order.</summary>
        private static List<RM_RollVert> Faces(List<RM_RollVert> v, List<int> t)
        {
            var o = new List<RM_RollVert>();
            for (int i = 0; i < t.Count; i += 3)
                if (v[t[i]].a + v[t[i + 1]].a + v[t[i + 2]].a > 0) { o.Add(v[t[i]]); o.Add(v[t[i + 1]]); o.Add(v[t[i + 2]]); }
            return o;
        }
    }
}
