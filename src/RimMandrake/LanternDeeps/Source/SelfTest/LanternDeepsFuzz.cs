// Approach B for LanternDeeps: seeded random ACTION SEQUENCES over the Verse-free kernel the mod calls,
//   DeepCollapseState<T>  (the collapse-warning machine: pending windows, released, forced).
// The model (roofs, the vanilla roof buffer and resolver) is this file's own; every decision comes from the
// production kernel. A failing sequence is shrunk by delta debugging and printed as `family seed N: message | actions`.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;

namespace RimMandrake.LanternDeeps.SelfTest
{
    internal static class LanternDeepsFuzz
    {
        public static long Cases, Steps;

        internal struct Act
        {
            public int kind, a, b, c;
            public string Name;
            public override string ToString() { return Name + "(" + a + "," + b + "," + c + ")"; }
        }

        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }

        internal static List<T> Shrink<T>(List<T> acts, Func<List<T>, bool> fails)
        {
            var cur = new List<T>(acts);
            for (int chunk = Math.Max(1, cur.Count / 2); chunk >= 1; chunk /= 2)
            {
                bool progress = true;
                while (progress)
                {
                    progress = false;
                    for (int i = 0; i + chunk <= cur.Count; i++)
                    {
                        var trial = new List<T>(cur);
                        trial.RemoveRange(i, chunk);
                        if (fails(trial)) { cur = trial; progress = true; break; }
                    }
                }
            }
            return cur;
        }

        private static List<string> Family(string name, int n, int baseSeed, Func<Random, int, List<Act>> gen, Func<int, List<Act>, string> run)
        {
            var fails = new List<string>();
            for (int k = 0; k < n; k++)
            {
                int seed = baseSeed + k;
                var r = new Random(seed * 7919 + 3);
                var acts = gen(r, r.Next(5, 160));
                Cases++;
                if (run(seed, acts) == null) continue;
                var min = Shrink(acts, t => run(seed, t) != null);
                fails.Add($"{name} seed {seed}: {run(seed, min)} | {string.Join(" ", min)}");
                if (fails.Count >= 5) break;
            }
            return fails;
        }

        private static List<Act> Gen(Random r, int len, string[] names, int[] weights)
        {
            int total = weights.Sum();
            var l = new List<Act>(len);
            for (int i = 0; i < len; i++)
            {
                int k = r.Next(total), kind = 0;
                while (k >= weights[kind]) { k -= weights[kind]; kind++; }
                l.Add(new Act { kind = kind, Name = names[kind], a = r.Next(1000), b = r.Next(1000), c = r.Next(100000) });
            }
            return l;
        }

        // ===================================================================== family: collapse

        private const int Cells = 12;

        private sealed class CollapseWorld
        {
            public DeepCollapseState<int> s = new DeepCollapseState<int>();
            public bool[] roofed = new bool[Cells];
            public bool[] supported = new bool[Cells];
            public List<int> marked = new List<int>();            // vanilla's roof collapse buffer
            public int now = 5000;
            public bool applies = true;                            // would the prefix hold a marking right now
            public bool enabled = true;                            // collapseWarningsEnabled
            public int window = 900;
            // model
            public Dictionary<int, int> deadline = new Dictionary<int, int>();    // expected pending cells and their deadlines
            public HashSet<int> expectForced = new HashSet<int>();                // forced marks the model expects alive
            public HashSet<int> authorised = new HashSet<int>();                  // cells a Resolve released, in the current resolver run
            public int[] collapses = new int[Cells];
        }

        private static CollapseWorld MakeCollapse(int seed)
        {
            var w = new CollapseWorld();
            var r = new Random(seed * 13 + 1);
            for (int i = 0; i < Cells; i++) { w.roofed[i] = r.Next(6) != 0; w.supported[i] = r.Next(3) == 0; }
            return w;
        }

        // Vanilla CollapseRoofsMarkedToCollapse + our prefix. `authorised` is what a Resolve just released.
        private static void RunResolver(CollapseWorld w, bool viaResolve)
        {
            if (w.marked.Count == 0) return;
            bool hold = true;
            if (w.applies)
            {
                var before = w.marked.ToList();
                w.s.Filter(w.marked, w.now, w.window);
                // every cell Resolve just released must pass through Filter untouched and collapse
                foreach (int c in w.authorised)
                    if (before.Contains(c))
                        Check(w.marked.Contains(c), $"released cell {c} was re-held by Filter instead of collapsing");
                // model: every non-authorised cell Filter removed from the buffer is now pending with a deadline (keeping an older one),
                // except the cells a Resolve just released, which stay marked and fall
                foreach (int c in before)
                    if (!w.authorised.Contains(c) && !w.deadline.ContainsKey(c)) w.deadline[c] = w.now + w.window;
            }
            else
            {
                w.s.PassThrough(w.marked);
                foreach (int c in w.marked) { w.deadline.Remove(c); w.expectForced.Remove(c); }
            }
            hold = w.applies && w.marked.Count == 0;
            if (hold) return;
            foreach (int c in w.marked.ToList())
            {
                // a collapse. With the prefix active the only cells that may reach here are ones a Resolve released.
                if (w.applies)
                    Check(w.authorised.Contains(c), $"cell {c} collapsed with no warning (nothing released it)");
                if (!w.roofed[c]) continue;                   // already open sky: vanilla skips it
                w.roofed[c] = false; w.collapses[c]++;
            }
            w.marked.Clear();
        }

        private static void CollapseStep(CollapseWorld w, Act a)
        {
            switch (a.kind)
            {
                case 0: // vanilla marks a roofed cell; the next resolver run sees it
                {
                    int c = a.a % Cells;
                    if (!w.roofed[c]) break;
                    if (!w.marked.Contains(c)) w.marked.Add(c);
                    break;
                }
                case 1: // a galuush blast: forced mark + vanilla mark
                {
                    int c = a.a % Cells;
                    if (!w.roofed[c]) break;
                    w.s.MarkForced(c); w.expectForced.Add(c);
                    if (!w.marked.Contains(c)) w.marked.Add(c);
                    break;
                }
                case 2: // the resolver runs on its own (vanilla's frequent call), possibly with warnings off
                {
                    RunResolver(w, false);
                    break;
                }
                case 3: // time passes and the component ticks
                {
                    w.now += new[] { 0, 30, 300, 899, 900, 901, 2000, 5000 }[a.b % 8];
                    if (w.s.Pending == 0) break;
                    if (!w.enabled)
                    {
                        var all = w.s.DueAll();
                        foreach (int c in all) w.deadline[c] = 0;
                        ResolveAndCollapse(w, all);
                        break;
                    }
                    var ripe = w.s.Ripe(w.now);
                    var expRipe = w.deadline.Where(kv => kv.Value <= w.now).Select(kv => kv.Key).OrderBy(x => x).ToList();
                    Check(ripe.OrderBy(x => x).SequenceEqual(expRipe), $"ripe {string.Join(",", ripe.OrderBy(x => x))} != cells whose deadline passed {string.Join(",", expRipe)}");
                    if (ripe.Count > 0) ResolveAndCollapse(w, ripe);
                    break;
                }
                case 4: w.supported[a.a % Cells] = !w.supported[a.a % Cells]; break;           // a prop is built or removed
                case 5: { int c = a.a % Cells; if (!w.roofed[c]) w.roofed[c] = true; break; }  // re-roofed
                case 6: w.enabled = !w.enabled; w.applies = w.enabled && !(a.b % 5 == 0); break; // setting; applies also off in map-gen
                case 7: w.applies = w.enabled && a.b % 4 != 0; break;
                case 8: // save + load: due and forced persist; released and the vanilla buffer do not
                {
                    var d = new Dictionary<int, int>(w.s.due); var f = new HashSet<int>(w.s.forced);
                    w.s = new DeepCollapseState<int> { due = d, forced = f };
                    w.s.EnsureNotNull();
                    w.marked.Clear();
                    w.expectForced.RemoveWhere(c => !w.deadline.ContainsKey(c));
                    break;
                }
                case 9: // ForceDueNow
                    foreach (int c in w.s.DueAll()) w.deadline[c] = 0;
                    break;
                case 10: w.window = new[] { 300, 900, 1800, 3600 }[a.b % 4]; break;
            }
            CollapseInvariants(w);
        }

        private static void ResolveAndCollapse(CollapseWorld w, List<int> ripe)
        {
            var wasForced = ripe.ToDictionary(c => c, c => w.expectForced.Contains(c));
            var res = w.s.Resolve(ripe, c => w.roofed[c], c => w.supported[c]);
            foreach (int c in ripe)
            {
                Check(!w.s.due.ContainsKey(c), $"resolved cell {c} is still pending");
                Check(!w.s.forced.Contains(c), $"resolved cell {c} is still forced");
                w.deadline.Remove(c); w.expectForced.Remove(c);
                bool shouldFall = w.roofed[c] && (wasForced[c] || !w.supported[c]);
                Check(res.fell.Contains(c) == shouldFall, $"cell {c} (roofed {w.roofed[c]}, supported {w.supported[c]}, forced {wasForced[c]}) {(res.fell.Contains(c) ? "fell" : "was held")}, expected {(shouldFall ? "fall" : "hold")}");
            }
            Check(res.fell.Count + res.held == ripe.Count, "fell + held != ripe");
            // the component marks them and re-runs the resolver
            w.authorised = new HashSet<int>(res.fell);
            foreach (int c in res.fell) if (!w.marked.Contains(c)) w.marked.Add(c);
            if (res.fell.Count > 0)
            {
                RunResolver(w, true);
                w.s.EndRelease();
            }
            w.authorised.Clear();
        }

        private static void CollapseInvariants(CollapseWorld w)
        {
            var s = w.s;
            Check(s.due.Keys.OrderBy(x => x).SequenceEqual(w.deadline.Keys.OrderBy(x => x)), $"pending {string.Join(",", s.due.Keys.OrderBy(x => x))} != model {string.Join(",", w.deadline.Keys.OrderBy(x => x))}");
            foreach (var kv in w.deadline) Check(s.due[kv.Key] == kv.Value, $"cell {kv.Key} deadline {s.due[kv.Key]} != {kv.Value} (extended or shortened)");
            // a forced mark is alive only while its cell is still on its way to a resolve: pending, or in the vanilla buffer awaiting the filter
            foreach (int c in s.forced) Check(s.due.ContainsKey(c) || w.marked.Contains(c), $"stale forced mark on cell {c}: not pending and not marked (a later unrelated collapse there would ignore its supports)");
            Check(s.forced.SetEquals(w.expectForced), $"forced {string.Join(",", s.forced.OrderBy(x => x))} != model {string.Join(",", w.expectForced.OrderBy(x => x))}");
            Check(s.released.Count == 0, $"released leftovers {string.Join(",", s.released)} outside a resolver run (they wave a later marking through unwarned)");
        }

        public static List<string> Collapse(int n, int baseSeed)
        {
            string[] names = { "Mark", "Blast", "Resolver", "Tick", "Prop", "Reroof", "Setting", "Applies", "Reload", "Due", "Window" };
            int[] weights = { 10, 3, 5, 8, 3, 3, 2, 2, 2, 1, 1 };
            return Family("collapse", n, baseSeed, (r, len) => Gen(r, len, names, weights), (seed, acts) =>
            {
                try { var w = MakeCollapse(seed); foreach (var a in acts) { CollapseStep(w, a); Steps++; } return null; }
                catch (Exception ex) { return ex.Message; }
            });
        }

        // ===================================================================== family: units

        private sealed class FakeBattery
        {
            public string name;
            public Wave3Kernel.Rect2 rect;
            public float stored;
            public float canAccept;
        }

        // The Deep's ground share holds in every cave, and a lamp counts only as far as it reaches.
        public static List<string> Ground()
        {
            var fails = new List<string>();
            var rnd = new Random(190);
            for (int i = 0; i < 400; i++)
            {
                Cases++; Steps++;
                // a cave inside one lobe of the noise: all its values lie close together, anywhere in the range
                int n = rnd.Next(1, 2500);
                float mid = (float)(rnd.NextDouble() * 2 - 1), width = (float)Math.Pow(10, -3 * rnd.NextDouble());
                var v = Enumerable.Range(0, n).Select(_ => mid + width * (float)rnd.NextDouble()).ToArray();
                var before = (float[])v.Clone();
                float share = i % 10 == 0 ? 0f : i % 10 == 1 ? 1f : (float)rnd.NextDouble();
                float cut = RM_DeepGroundKernel.ShareThreshold(v, share);
                int got = v.Count(x => x >= cut), want = (int)Math.Round(share * n);
                int ties = v.Count(x => x == cut);
                if (got < want || got > want + Math.Max(0, ties - 1)) fails.Add($"ground: case {i}: {got} of {n} cells for a share of {share}, wanted {want}");
                if (!v.SequenceEqual(before)) fails.Add($"ground: case {i}: the caller's values were reordered");
            }
            void Near(string what, float got, float want) { Cases++; Steps++; if (float.IsNaN(got) || Math.Abs(got - want) > 1e-4f) fails.Add($"ground: {what}: {got}, wanted {want}"); }
            Near("no cells", RM_DeepGroundKernel.ShareThreshold(new float[0], 0.7f), float.MaxValue);
            Near("lamp at the feet", RM_DeepGroundKernel.BroughtLight(0.5f, 0f, 10f), 0.5f);
            Near("lamp at half its reach", RM_DeepGroundKernel.BroughtLight(0.5f, 5f, 10f), 0.5f);
            Near("lamp at three quarters", RM_DeepGroundKernel.BroughtLight(0.5f, 7.5f, 10f), 0.25f);
            Near("lamp at its edge", RM_DeepGroundKernel.BroughtLight(0.5f, 10f, 10f), 0f);
            Near("lamp out of reach", RM_DeepGroundKernel.BroughtLight(0.5f, 11f, 10f), 0f);
            Near("lamp behind a wall", RM_DeepGroundKernel.BroughtLight(0f, 2f, 10f), 0f);
            Near("dim ground caps the lamp", RM_DeepGroundKernel.BroughtLight(0.1f, 2f, 10f), 0.1f);
            Near("lamp with no reach", RM_DeepGroundKernel.BroughtLight(0.5f, 0f, 0f), 0f);
            return fails;
        }

        public static List<string> Units()
        {
            var fails = new List<string>();
            void Fail(string m) { fails.Add("units: " + m); }
            Cases++;
            // an already pending cell keeps its deadline when marked again
            var s = new DeepCollapseState<int>();
            var m1 = new List<int> { 4 }; s.Filter(m1, 100, 900);
            var m2 = new List<int> { 4 }; bool fresh = s.Filter(m2, 700, 900);
            if (fresh || s.due[4] != 1000) Fail("re-marking a pending cell moved its deadline to " + s.due[4]);
            if (m2.Count != 0) Fail("re-marking a pending cell left it in the vanilla buffer");
            Steps++;

            // Tapper beside a 2-battery bank: wild skips an empty adjacent battery and drains the charged neighbour
            Cases++;
            var bankWild = new[]
            {
                new FakeBattery { name = "empty", rect = new Wave3Kernel.Rect2(10, 10, 10, 11), stored = 0f, canAccept = 600f },
                new FakeBattery { name = "charged", rect = new Wave3Kernel.Rect2(11, 10, 11, 11), stored = 600f, canAccept = 0f },
            };
            var pickedWild = Wave3Kernel.PickBeside(bankWild, 11, 12, b => b.rect, b => b.stored > 0f);
            if (pickedWild == null || pickedWild.name != "charged")
                Fail("wild tapper at (11,12) picked " + (pickedWild?.name ?? "null") + " instead of charged battery");
            Steps++;

            // Tame tapper beside a 2-battery bank: skips a full adjacent battery and pours into the empty neighbour
            Cases++;
            var bankTame = new[]
            {
                new FakeBattery { name = "full", rect = new Wave3Kernel.Rect2(10, 10, 10, 11), stored = 600f, canAccept = 0f },
                new FakeBattery { name = "empty", rect = new Wave3Kernel.Rect2(11, 10, 11, 11), stored = 0f, canAccept = 600f },
            };
            var pickedTame = Wave3Kernel.PickBeside(bankTame, 11, 12, b => b.rect, b => b.canAccept > 0f);
            if (pickedTame == null || pickedTame.name != "empty")
                Fail("tame tapper at (11,12) picked " + (pickedTame?.name ?? "null") + " instead of empty battery");
            Steps++;

            // 1x2 middle battery in a 3-battery bank against a south wall (z=9): open hall at z=12 must be approachable
            Cases++;
            var blocked = new HashSet<(int, int)>
            {
                (9, 9), (10, 9), (11, 9),
                (9, 10), (10, 10), (11, 10),
                (9, 11), (10, 11), (11, 11),
            };
            var midBat = new Wave3Kernel.Rect2(10, 10, 10, 11);
            bool okApproach = Wave3Kernel.TryApproach(midBat, 10, 15, (x, z) => !blocked.Contains((x, z)), out int ax, out int az);
            if (!okApproach || ax != 10 || az != 12)
                Fail($"approach to 1x2 middle battery got ok={okApproach} ({ax},{az}), expected (10,12)");
            Steps++;

            // 1x1 standable target (e.g. loose fire) still approaches its own cell directly
            Cases++;
            bool okFire = Wave3Kernel.TryApproach(new Wave3Kernel.Rect2(5, 5, 5, 5), 1, 5, (x, z) => true, out int fx, out int fz);
            if (!okFire || fx != 5 || fz != 5)
                Fail($"approach to 1x1 standable fire got ok={okFire} ({fx},{fz}), expected (5,5)");
            Steps++;

            return fails;
        }

        public static bool Run(double scale, int? oneSeed, string only)
        {
            var sw = Stopwatch.StartNew();
            bool ok = true;
            int N(int n) { return oneSeed.HasValue ? 1 : (int)(n * scale); }
            int S(int baseSeed) { return oneSeed ?? baseSeed; }
            var fam = new (string name, Func<List<string>> run)[]
            {
                ("collapse", () => Collapse(N(6000), S(1))),
                ("units", () => Units()),
                ("ground", () => Ground()),
            };
            foreach (var f in fam)
            {
                if (only != null && f.name != only) continue;
                long c0 = Cases, s0 = Steps; var t = Stopwatch.StartNew();
                var fails = f.run();
                Console.WriteLine($"fuzz {f.name}: {Cases - c0} cases, {Steps - s0} steps, {t.Elapsed.TotalSeconds:F2}s, {(fails.Count == 0 ? "0 failures" : fails.Count + " FAILURES")}");
                foreach (var m in fails) Console.WriteLine("FAIL " + m);
                if (fails.Count > 0) ok = false;
            }
            if (only != null && !fam.Any(f => f.name == only)) { Console.WriteLine("FAIL unknown --fuzz-only family: " + only); return false; }
            if (Cases == 0) { Console.WriteLine("FAIL no cases ran (--fuzz-scale too small?); a fuzz that checked nothing is not a pass"); return false; }
            Console.WriteLine($"lanterndeeps fuzz: {Cases} cases, {Steps} steps, {sw.Elapsed.TotalSeconds:F2}s total -> {(ok ? "OK" : "FAILED")}");
            return ok;
        }
    }
}
