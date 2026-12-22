// Approach B for Webwork: seeded fuzz over the Verse-free kernel the mod calls (../Kernel/RM_WebworkKernel.cs):
//   relay     the nest wall's egg-clutch timer: ticks, mother dying and returning, clutches mined, multiplier changes
//   tables    gridded / exhaustive checks: emergent spawn gate, biome score, nest and site margins, the site roll,
//             intervals over the Mod Settings slider ranges
// A failing action sequence is shrunk (delta debugging) and printed as `family seed N: message | actions`.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;

namespace RimMandrake.Webwork.SelfTest
{
    internal static class WebworkFuzz
    {
        public static long Cases, Steps, Lays, Dying;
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

        private struct Act
        {
            public int kind, a, b; public bool f;
            public override string ToString() { return "k" + kind + "(" + a + "," + b + (f ? ",T" : "") + ")"; }
        }

        // ════════════════════════ relay ════════════════════════
        private enum RA { Tick, BigTick, Mother, Def, Clutch, Mine, Mult, Move }

        private static string RunRelay(IList<Act> acts, int seed, bool count)
        {
            var rr = new Random(seed ^ 0x2545f491);
            int now = rr.Next(1000), next = -1; float mult = 1f; bool mother = true, def = true;
            var clutches = new List<(int dx, int dz)>();
            int radius = 4; long lays = 0; int lastLay = -1; int minDays = 20, maxDays = 30; int stepNo = 0;
            Func<float> daysRoll = () => minDays + (float)rr.NextDouble() * (maxDays - minDays);
            next = now + RM_EggRelayKernel.IntervalTicks(daysRoll(), mult);   // PostSpawnSetup
            long startedAt = now;
            try
            {
                foreach (Act a in acts)
                {
                    stepNo++; if (count) Steps++;
                    switch ((RA)a.kind)
                    {
                        case RA.Mother: mother = a.f; break;
                        case RA.Def: def = a.b % 6 != 0; break;
                        case RA.Mult: mult = new[] { 0.1f, 0.5f, 1f, 2f, 3f, 0.01f, -1f }[a.b % 7]; break;
                        case RA.Clutch: clutches.Add((a.a % 17 - 8, a.b % 17 - 8)); break;
                        case RA.Mine: if (clutches.Count > 0) clutches.RemoveAt(a.a % clutches.Count); break;
                        case RA.Move: clutches.Clear(); break;
                        case RA.Tick:
                        case RA.BigTick:
                            {
                                int rare = a.kind == (int)RA.Tick ? 1 + a.a % 40 : 100 + a.a % 600;
                                for (int t = 0; t < rare; t++)
                                {
                                    now += 250;
                                    int nextBefore = next;
                                    bool nearby = clutches.Any(c => RM_EggRelayKernel.ClutchNearby(c.dx, c.dz, radius));
                                    // the independent restatement of "nearby": any clutch within 8 cells, Euclidean
                                    bool specNearby = clutches.Any(c => c.dx * c.dx + c.dz * c.dz <= 64);
                                    Check(nearby == specNearby, "ClutchNearby disagrees at " + string.Join(";", clutches));
                                    RelayPlan plan = now < next ? RelayPlan.NotDue : !mother ? RelayPlan.DyingNest : (!def || specNearby) ? RelayPlan.Reschedule : RelayPlan.Place;
                                    RelayPlan got = RM_EggRelayKernel.Plan(now, next, mother, def, nearby);
                                    Check(plan == got, $"Plan {got} spec {plan} (now {now} next {next} mother {mother} def {def} nearby {specNearby})");
                                    if (got == RelayPlan.NotDue || got == RelayPlan.DyingNest)
                                    {
                                        Check(next == nextBefore, "a non-firing check moved the due tick");
                                        if (got == RelayPlan.DyingNest) Dying++;
                                        continue;
                                    }
                                    if (got == RelayPlan.Place)
                                    {
                                        Check(mother && def && !specNearby && now >= nextBefore, "laid under the wrong conditions");
                                        int toPlace = 1 + (a.b + t) % 2;
                                        for (int k = 0; k < toPlace; k++) clutches.Add((rr.Next(-radius, radius + 1), rr.Next(-radius, radius + 1)));
                                        lays++; Lays++; lastLay = now;
                                    }
                                    float days = daysRoll();
                                    int iv = RM_EggRelayKernel.IntervalTicks(days, mult);
                                    Check(iv >= 1, "interval below one tick");
                                    double want = days * 60000.0 * Math.Max(0.01f, mult);
                                    Check(Math.Abs(iv - want) <= 1.0 + want * 1e-6, "interval " + iv + " vs " + want);
                                    next = now + iv;
                                    Check(next > now, "re-armed in the past");
                                }
                                break;
                            }
                    }
                    Check(lays <= (now - startedAt) / (long)(20 * 60000 * 0.01f) + 1, "more lays than the fastest allowed cadence");
                }
                return null;
            }
            catch (Exception e) { return "step " + stepNo + ": " + e.Message; }
        }

        private static Act[] GenRelay(Random r, int len)
        {
            var a = new Act[len];
            for (int i = 0; i < len; i++)
            {
                int k = r.Next(100);
                RA kind = k < 40 ? RA.Tick : k < 52 ? RA.BigTick : k < 62 ? RA.Mother : k < 66 ? RA.Def : k < 78 ? RA.Clutch : k < 90 ? RA.Mine : k < 95 ? RA.Mult : RA.Move;
                a[i] = new Act { kind = (int)kind, a = r.Next(1 << 12), b = r.Next(1 << 12), f = r.Next(3) != 0 };
            }
            return a;
        }

        private static List<string> Relay(int n, int seed0)
        {
            var fails = new List<string>();
            for (int i = 0; i < n; i++)
            {
                int seed = seed0 + i; var r = new Random(seed);
                var acts = GenRelay(r, 30 + r.Next(170)); Cases++;
                if (RunRelay(acts, seed, true) == null) continue;
                var small = Shrink(acts.ToList(), t => RunRelay(t, seed, false) != null);
                fails.Add($"relay seed {seed}: {RunRelay(small, seed, false)} | {string.Join(" ", small)}");
                if (fails.Count >= 3) break;
            }
            return fails;
        }

        // ════════════════════════ tables ════════════════════════
        private static List<string> Tables(int n, int seed0)
        {
            var fails = new List<string>();
            Action<string, Action> run = (name, act) =>
            {
                Cases++;
                try { act(); } catch (Exception e) { fails.Add("tables " + name + ": " + e.Message); }
            };

            // emergent spawn gate: exhaustive over the booleans, gridded over chance x multiplier x draw
            run("emergent", () =>
            {
                float[] chances = { 0f, 0.03f, 0.5f, 1f };
                float[] mults = { 0f, 0.5f, 1f, 3f };
                float[] draws = { 0f, 0.0299f, 0.03f, 0.0899f, 0.09f, 0.5f, 0.99999f, 1f };   // Random.value reaches 1.0
                foreach (bool en in new[] { false, true }) foreach (bool map in new[] { false, true }) foreach (bool van in new[] { false, true })
                            foreach (float c in chances) foreach (float m in mults) foreach (float u in draws)
                                    {
                                        Steps++;
                                        double p = c * m;
                                        bool spec = en && map && van && (p >= 1.0 ? true : p <= 0.0 ? false : u < p);
                                        // float product: compare through the same float expression the mod uses
                                        float pf = c * m;
                                        bool spec2 = en && map && van && (pf >= 1f ? true : pf <= 0f ? false : u < pf);
                                        bool got = RM_EmergentKernel.Fires(en, map, van, c, m, u);
                                        Check(got == spec2, $"Fires({en},{map},{van},{c},{m},{u}) = {got}, spec {spec2}");
                                        if (!en || !map || !van) Check(!got, "fired through a closed gate");
                                        if (c * m <= 0f) Check(!got, "fired at zero chance");
                                        if (c * m >= 1f && en && map && van) Check(got, "did not fire at certainty");
                                    }
            });

            // biome score
            run("biome", () =>
            {
                var r = new Random(seed0 + 7);
                for (int i = 0; i < n * 40; i++)
                {
                    Steps++;
                    float temp = (float)(r.NextDouble() * 90 - 10), rain = (float)(r.NextDouble() * 8000), elev = (float)(r.NextDouble() * 2000);
                    bool water = r.Next(8) == 0, mtn = r.Next(6) == 0, none = r.Next(30) == 0, en = r.Next(10) != 0;
                    float sc = RM_WebworkBiomeKernel.Score(en, none, water, temp, rain, elev, mtn);
                    if (!en) { Check(sc == 0f, "disabled worker scored " + sc); continue; }
                    if (none || water) { Check(sc == -100f, "water / no tile scored " + sc); continue; }
                    bool inBand = temp >= 30f && temp <= 60f && rain >= 1800f && elev <= 1000f && !mtn;
                    if (!inBand) { Check(sc == 0f, $"out of band scored {sc} (t {temp} r {rain} e {elev} m {mtn})"); continue; }
                    double spec = 28.0 + (temp - 30.0) * 1.2 + (rain - 1800.0) / 200.0;
                    Check(Math.Abs(sc - spec) < 1e-2, $"score {sc} spec {spec}");
                    Check(sc >= 28f, "in-band score below the base");
                    // monotone: hotter or wetter never scores lower
                    float hot = RM_WebworkBiomeKernel.Score(true, false, false, Math.Min(60f, temp + 1f), rain, elev, mtn);
                    float wet = RM_WebworkBiomeKernel.Score(true, false, false, temp, rain + 100f, elev, mtn);
                    Check(hot >= sc - 1e-3 && wet >= sc, "score not monotone in heat / rainfall");
                }
                // band edges (inclusive on both ends, wet floor inclusive, elevation ceiling inclusive)
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 30f, 1800f, 1000f, false) == 28f, "lower edge excluded");
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 60f, 1800f, 0f, false) > 28f, "upper heat edge excluded");
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 29.99f, 3000f, 0f, false) == 0f, "below band scored");
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 60.01f, 3000f, 0f, false) == 0f, "above band scored");
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 45f, 1799.9f, 0f, false) == 0f, "too dry scored");
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 45f, 3000f, 1000.1f, false) == 0f, "too high scored");
                // beaten by a vanilla biome only where it should be: the best in-band score is far above a typical vanilla 0..30 worker
                Check(RM_WebworkBiomeKernel.Score(true, false, false, 60f, 6000f, 0f, false) <= 28f + 36f + 21f + 1e-3, "score ceiling at the band corner");
            });

            // nest and site margins
            run("margins", () =>
            {
                var r = new Random(seed0 + 11);
                for (int i = 0; i < n * 40; i++)
                {
                    Steps++;
                    int mx = 100 + r.Next(250), mz = 100 + r.Next(250), x = r.Next(-3, mx + 3), z = r.Next(-3, mz + 3);
                    bool got = RM_EggRelayKernel.InBoundsWithMargin(x, z, mx, mz, 8);
                    bool spec = x >= 8 && z >= 8 && x <= mx - 9 && z <= mz - 9;
                    Check(got == spec, $"InBoundsWithMargin({x},{z}) on {mx}x{mz}");
                    int w = 15, h = 9, sx = r.Next(-3, mx + 3), sz = r.Next(-3, mz + 3);
                    bool gs = RM_UrravethKernel.SiteInMargin(sx, sz, sx + w - 1, sz + h - 1, mx, mz, 8);
                    bool ss = Enumerable.Range(sx, w).All(cx => cx >= 8 && cx < mx - 8) && Enumerable.Range(sz, h).All(cz => cz >= 8 && cz < mz - 8);
                    Check(gs == ss, $"SiteInMargin at {sx},{sz} on {mx}x{mz}");
                }
                Check(RM_EggRelayKernel.RingWantsMore(0, 2) && RM_EggRelayKernel.RingWantsMore(1, 2) && !RM_EggRelayKernel.RingWantsMore(2, 2), "ring want");
                Check(RM_EggRelayKernel.NeedsFallback(0) && !RM_EggRelayKernel.NeedsFallback(1), "fallback");
                Check(RM_EggRelayKernel.RichEnough(0.6f, 0.6f) && !RM_EggRelayKernel.RichEnough(0.59f, 0.6f), "rich soil edge");
            });

            // intervals over the Mod Settings slider ranges
            run("settings-ranges", () =>
            {
                // egg relay multiplier 0.1..3
                for (float m = 0.1f; m <= 3f; m += 0.1f)
                    for (float days = 20f; days <= 30f; days += 2.5f)
                    {
                        Steps++;
                        int iv = RM_EggRelayKernel.IntervalTicks(days, m);
                        Check(iv > 60000 * 20 * 0.1f * 0.99f, "relay interval too short at x" + m);
                        Check(RM_EggRelayKernel.IntervalTicks(days + 1f, m) >= iv && RM_EggRelayKernel.IntervalTicks(days, m + 0.1f) >= iv, "interval not monotone");
                    }
                Check(RM_EggRelayKernel.IntervalTicks(0f, 1f) == 1 && RM_EggRelayKernel.IntervalTicks(20f, 0f) == (int)Math.Round(20f * 60000f * 0.01f) && RM_EggRelayKernel.IntervalTicks(20f, -3f) == RM_EggRelayKernel.IntervalTicks(20f, 0f), "interval floors");
                for (float m = 0.25f; m <= 4f; m += 0.25f) { Steps++; Check(RM_EmergentKernel.ScaledInterval(60000, m) == (int)(60000 * m), "front interval x" + m); }
                foreach (int bi in new[] { 59999, 60001, 33333, 1234567 })
                    for (float m = 0.25f; m <= 4f; m += 0.25f) Check(RM_EmergentKernel.ScaledInterval(bi, m) == (int)(bi * m), $"front interval {bi} x{m}");
                Check(RM_EmergentKernel.ScaledInterval(60000, 0.25f) == 15000 && RM_EmergentKernel.ScaledInterval(60000, 4f) == 240000, "front interval ends");
            });

            // Rand.Chance semantics
            run("chance", () =>
            {
                Check(RM_UrravethKernel.Chance(1f, 1f) && RM_UrravethKernel.Chance(1f, 0.999f) && RM_UrravethKernel.Chance(2f, 0.5f) && !RM_UrravethKernel.Chance(0f, 0f) && !RM_UrravethKernel.Chance(-1f, 0f), "chance ends");
                Check(RM_UrravethKernel.Chance(0.25f, 0.2499f) && !RM_UrravethKernel.Chance(0.25f, 0.25f), "chance edge");
                Check(RM_UrravethKernel.RollSite(true, 1f, 0.9f) && !RM_UrravethKernel.RollSite(false, 1f, 0f) && !RM_UrravethKernel.RollSite(true, 0f, 0f), "site roll");
            });

            return fails;
        }

        // ════════════════════════ webnet (WEBWORK_TERRAIN_WEATHER_PASS_1) ════════════════════════
        public static long NetSites, NetEdges, NetCables, NetCarpet, NetCramped;

        /// <summary>Random map sizes, nests and blocked-cell masks through RM_WebNetKernel, checked against restated rules: sites
        /// inside the margin, spaced, accepted by the mask, nest first; the spanning tree joins every site with n-1 edges and is no
        /// longer than a star from any site; every raster is 8-connected, repeat-free, starts and ends on its endpoints and never
        /// strays further from the chord than the sag plus one; through-cables end on the map border; carpet only within r+1 and
        /// always within r; the strand budget is monotone, zero at zero; strand offsets stay in reach and never (0,0).</summary>
        private static List<string> WebNet(int cases, int seed0)
        {
            var fails = new List<string>();
            for (int k = 0; k < cases; k++)
            {
                int seed = seed0 + k;
                try
                {
                    var rng = new Random(seed);
                    int w = rng.Next(10, 300), h = rng.Next(10, 300);
                    bool hasNest = rng.Next(4) != 0;
                    (int x, int z)? nest = hasNest ? (rng.Next(0, w), rng.Next(0, h)) : ((int, int)?)null;
                    double blockedFrac = rng.NextDouble() * 0.6;
                    var mask = new HashSet<(int, int)>();
                    Func<int, int, bool> ok = (x, z) =>
                    {
                        Steps++;
                        if (mask.Contains((x, z))) return false;
                        return new Random(x * 7919 + z * 104729 + seed).NextDouble() >= blockedFrac;
                    };
                    int extra = rng.Next(0, 6);
                    var krng = new Random(seed * 31 + 7);
                    var sites = RM_WebNetKernel.PlanSites(nest, w, h, extra, krng, ok);
                    Cases++;
                    NetSites += sites.Count;
                    if (hasNest) Check(sites.Count >= 1 && sites[0] == nest.Value, "nest is not site 0");
                    else Check(sites.Count <= extra, "sites without a nest exceed extra");
                    Check(sites.Count <= (hasNest ? 1 : 0) + extra, "more sites than asked for");
                    if (w <= 2 * RM_WebNetKernel.SiteMargin || h <= 2 * RM_WebNetKernel.SiteMargin)
                    {
                        NetCramped++;
                        Check(sites.Count == (hasNest ? 1 : 0), "a cramped map got extra sites");
                    }
                    for (int i = hasNest ? 1 : 0; i < sites.Count; i++)
                    {
                        var s = sites[i];
                        Check(RM_WebNetKernel.InMargin(s.x, s.z, w, h, RM_WebNetKernel.SiteMargin), "site outside the margin");
                        Check(ok(s.x, s.z), "site the mask refuses");
                        for (int j = 0; j < i; j++)
                        {
                            double d = Math.Sqrt(Math.Pow(s.x - sites[j].x, 2) + Math.Pow(s.z - sites[j].z, 2));
                            Check(d >= RM_WebNetKernel.MinSiteSpacing, "two sites closer than the spacing: " + d);
                        }
                    }
                    // spanning tree
                    var edges = RM_WebNetKernel.SpanningEdges(sites);
                    NetEdges += edges.Count;
                    Check(edges.Count == Math.Max(0, sites.Count - 1), "spanning tree has " + edges.Count + " edges for " + sites.Count + " sites");
                    var parent = Enumerable.Range(0, sites.Count).ToArray();
                    int Find(int a) { while (parent[a] != a) a = parent[a] = parent[parent[a]]; return a; }
                    double treeLen = 0;
                    foreach (var e in edges)
                    {
                        Check(e.a != e.b && e.a >= 0 && e.b >= 0 && e.a < sites.Count && e.b < sites.Count, "bad edge");
                        int ra = Find(e.a), rb = Find(e.b);
                        Check(ra != rb, "spanning tree has a cycle");
                        parent[ra] = rb;
                        treeLen += Math.Sqrt(RM_WebNetKernel.Dist2(sites[e.a].x, sites[e.a].z, sites[e.b].x, sites[e.b].z));
                    }
                    for (int i = 1; i < sites.Count; i++) Check(Find(i) == Find(0), "spanning tree leaves a site disconnected");
                    for (int c = 0; c < sites.Count; c++)
                    {
                        double star = 0;
                        for (int i = 0; i < sites.Count; i++) star += Math.Sqrt(RM_WebNetKernel.Dist2(sites[c].x, sites[c].z, sites[i].x, sites[i].z));
                        Check(treeLen <= star + 1e-6, "spanning tree longer than a star");
                    }
                    // through-cables
                    var segs = RM_WebNetKernel.ThroughSegments(sites, w, h, RM_WebNetKernel.ThroughCables, krng);
                    Check(segs.Count == 2 * RM_WebNetKernel.ThroughCables, "through segments " + segs.Count);
                    for (int i = 0; i < segs.Count; i += 2)
                    {
                        var e0 = segs[i].a; var e1 = segs[i + 1].b;
                        Check(segs[i].b == segs[i + 1].a, "a through-cable's halves do not meet");
                        foreach (var e in new[] { e0, e1 })
                        {
                            Check(e.x >= 0 && e.z >= 0 && e.x < w && e.z < h, "through-cable end out of bounds");
                            Check(e.x == 0 || e.z == 0 || e.x == w - 1 || e.z == h - 1 || e == segs[i].b, "through-cable does not reach the border: " + e + " on " + w + "x" + h);
                        }
                    }
                    // rasters of every segment
                    var all = new List<((int x, int z) a, (int x, int z) b)>();
                    foreach (var e in edges) all.Add((sites[e.a], sites[e.b]));
                    all.AddRange(segs);
                    foreach (var seg in all)
                    {
                        int len = (int)Math.Sqrt(RM_WebNetKernel.Dist2(seg.a.x, seg.a.z, seg.b.x, seg.b.z));
                        float sag = RM_WebNetKernel.Sag(len, krng.NextDouble(), krng.Next(2) == 0);
                        Check(Math.Abs(sag) <= RM_WebNetKernel.SagMax * len + 1e-4 && Math.Abs(sag) >= RM_WebNetKernel.SagMin * len - 1e-4, "sag out of range");
                        var cells = RM_WebNetKernel.Raster(seg.a.x, seg.a.z, seg.b.x, seg.b.z, sag);
                        NetCables += cells.Count;
                        Check(cells.Count >= 1 && cells[0] == seg.a && cells[cells.Count - 1] == seg.b, "raster does not run endpoint to endpoint");
                        Check(cells.Distinct().Count() == cells.Count, "raster repeats a cell");
                        for (int i = 1; i < cells.Count; i++)
                            Check(Math.Max(Math.Abs(cells[i].x - cells[i - 1].x), Math.Abs(cells[i].z - cells[i - 1].z)) == 1, "raster not 8-connected at " + i);
                        double L = Math.Sqrt(RM_WebNetKernel.Dist2(seg.a.x, seg.a.z, seg.b.x, seg.b.z));
                        foreach (var c in cells)
                        {
                            double dev = L > 0 ? Math.Abs((c.x - seg.a.x) * (seg.b.z - seg.a.z) - (c.z - seg.a.z) * (seg.b.x - seg.a.x)) / L
                                               : Math.Sqrt(RM_WebNetKernel.Dist2(c.x, c.z, seg.a.x, seg.a.z));
                            Check(dev <= Math.Abs(sag) + 1.5, "raster strays " + dev + " from its chord (sag " + sag + ")");
                        }
                    }
                    // carpet
                    int r = RM_WebNetKernel.CarpetRadius(krng);
                    Check(r >= RM_WebNetKernel.CarpetRadiusMin && r <= RM_WebNetKernel.CarpetRadiusMax, "carpet radius " + r);
                    for (int dx = -r - 3; dx <= r + 3; dx++)
                        for (int dz = -r - 3; dz <= r + 3; dz++)
                        {
                            int hsh = krng.Next();
                            bool on = RM_WebNetKernel.CarpetAt(dx, dz, r, hsh);
                            long d2 = (long)dx * dx + (long)dz * dz;
                            if (on) NetCarpet++;
                            if (d2 <= (long)r * r) Check(on, "a cell inside the carpet radius is bare");
                            if (d2 > (long)(r + 1) * (r + 1)) Check(!on, "carpet beyond r+1 at " + dx + "," + dz);
                        }
                    // strands
                    float m1 = (float)(krng.NextDouble() * 3), m2 = m1 + (float)(krng.NextDouble() * 3);
                    Check(RM_WebNetKernel.StrandBudget(w, h, 0f) == 0 && RM_WebNetKernel.StrandBudget(w, h, -1f) == 0, "strands at density 0");
                    Check(RM_WebNetKernel.StrandBudget(w, h, m1) <= RM_WebNetKernel.StrandBudget(w, h, m2), "strand budget not monotone");
                    var off = RM_WebNetKernel.StrandOffset(krng);
                    Check(!(off.dx == 0 && off.dz == 0) && Math.Abs(off.dx) <= RM_WebNetKernel.StrandReach && Math.Abs(off.dz) <= RM_WebNetKernel.StrandReach, "strand offset " + off);
                }
                catch (Exception ex)
                {
                    fails.Add("webnet seed " + seed + ": " + ex.Message);
                    if (fails.Count >= 5) break;
                }
            }
            return fails;
        }

        public static long ResaleStocked, ResaleRefused;
        private static List<string> Resale(int n, int seed)
        {
            var fails = new List<string>(); var rng = new Random(seed);
            for (int i = 0; i < n; i++)
            {
                Cases++;
                bool strip = rng.Next(2) == 0, on = rng.Next(2) == 0;
                float chance = (float)(rng.NextDouble() * 1.4 - 0.2);
                double roll = rng.NextDouble();
                bool got = RM_ThrixweaveResaleKernel.Stocks(strip, on, chance, roll);
                bool want = strip && on && chance > 0f && roll < chance;
                if (got != want) fails.Add($"Stocks({strip},{on},{chance},{roll}) = {got}, want {want}");
                if (got) ResaleStocked++; else ResaleRefused++;
                if (!strip && got) fails.Add("stocked with the strip off");
                int lim = rng.Next(1, 100), rolled = rng.Next(-5, 300);
                int c = RM_ThrixweaveResaleKernel.Count(rolled, lim);
                int wantCount = rolled < 0 ? 0 : rolled > lim ? lim : rolled;
                if (c != wantCount) fails.Add($"Count({rolled},{lim}) = {c}, want {wantCount}");
            }
            return fails;
        }

        // ════════════════════════ siege ════════════════════════
        // WEB_SIEGE_DESIGN_SPIDERS_BRING_SHADE (RM_WebworkSiegeKernel). Independent restatements of the owner's answers and the
        // spec's rules: shaded-only with fail-closed, the hook skipping only neighbour+shade, counts clamped and monotone, the
        // spin score's preferences, press/break, the per-siege yield cap under random cut sequences, and the cocoon clock.
        public static long SiegeEligible, SiegeRefused, SiegeCapHit, SiegeCocoonKills;

        private static List<string> Siege(int n, int seed)
        {
            var fails = new List<string>(); var rng = new Random(seed);
            for (int i = 0; i < n; i++)
            {
                Cases++;
                bool on = rng.Next(4) != 0, hook = rng.Next(5) == 0, ww = rng.Next(8) == 0, nb = rng.Next(3) != 0, meas = rng.Next(4) != 0;
                int sampled = rng.Next(-5, 3000), shaded = rng.Next(-5, 3200);
                float min = (float)(rng.NextDouble() * 1.1 - 0.05);
                SiegeEligibility e = RM_WebworkSiegeKernel.Eligibility(on, hook, ww, nb, meas, sampled, shaded, min);
                double frac = sampled <= 0 ? 0 : Math.Max(0, Math.Min(shaded, sampled)) / (double)sampled;
                bool want = on && !ww && (hook || (nb && meas && sampled >= RM_WebworkSiegeKernel.MinShadeSamples && frac >= min - 1e-6));
                if ((e == SiegeEligibility.Eligible) != want && Math.Abs(frac - min) > 1e-4)
                    fails.Add($"Eligibility(on={on},hook={hook},ww={ww},nb={nb},meas={meas},{sampled},{shaded},{min}) = {e}, want eligible={want}");
                if (e == SiegeEligibility.Eligible) SiegeEligible++; else SiegeRefused++;
                if (!on && e != SiegeEligibility.Disabled) fails.Add("master off but " + e);
                if (on && ww && e != SiegeEligibility.WebworkMapItself) fails.Add("Webwork map itself but " + e);
                if (on && !ww && !hook && nb && !meas && e == SiegeEligibility.Eligible) fails.Add("unmeasurable shade let it fire (must fail closed)");

                float pts = (float)(rng.NextDouble() * 20000 - 500), st = (float)(rng.NextDouble() * 3.2);
                int c = RM_WebworkSiegeKernel.SpiderCount(pts, st), c2 = RM_WebworkSiegeKernel.SpiderCount(pts + (float)rng.NextDouble() * 500, st);
                int hi = Math.Max(2, (int)Math.Round(8 * Math.Max(0.05, st), MidpointRounding.AwayFromZero));
                if (c < 2 || c > hi) fails.Add($"SpiderCount({pts},{st}) = {c} outside [2,{hi}]");
                if (c2 < c) fails.Add($"SpiderCount not monotone in points: {c} then {c2}");

                float sp = (float)(rng.NextDouble() * 4);
                int t = RM_WebworkSiegeKernel.SpinTicks(sp), tf = RM_WebworkSiegeKernel.SpinTicks(sp + 0.5f);
                if (t < RM_WebworkSiegeKernel.MinSpinTicks || tf > t) fails.Add($"SpinTicks({sp}) = {t}, faster {tf}");

                float d = (float)(rng.NextDouble() * 200), ds = (float)(rng.NextDouble() * 9);
                int w = rng.Next(0, 9), a = rng.Next(0, 9);
                float s0 = RM_WebworkSiegeKernel.SpinScore(d, ds, w, a);
                if (RM_WebworkSiegeKernel.SpinScore(d - 1f, ds, w, a) < s0 && d >= 1f) fails.Add("nearer the colony scored lower");
                if (RM_WebworkSiegeKernel.SpinScore(d, ds, w + 1, a) < s0) fails.Add("beside more web scored lower");
                if (RM_WebworkSiegeKernel.SpinScore(d, ds, w, a + 1) < s0) fails.Add("beside more anchors scored lower");

                bool near = rng.Next(5) == 0; int spun = rng.Next(0, 500), since = rng.Next(0, 300000);
                bool press = RM_WebworkSiegeKernel.ShouldPress(near, spun, since);
                if (press != (near || spun >= RM_WebworkSiegeKernel.PressAfterSpun || since >= RM_WebworkSiegeKernel.PressAfterTicks)) fails.Add("ShouldPress mismatch");
                float days = (float)(rng.NextDouble() * 10);
                if (RM_WebworkSiegeKernel.TimedOut(since, days) != (since >= (int)(Math.Max(0.1f, days) * 60000))) fails.Add("TimedOut mismatch");
                if (RM_WebworkSiegeKernel.MaySpinMore(spun) != (spun < RM_WebworkSiegeKernel.MaxSpunPerSiege)) fails.Add("MaySpinMore mismatch");

                // the farm guard: a random cut sequence against one siege's ledger never yields more than the cap
                int cap = rng.Next(-3, 120), per = rng.Next(0, 6), ledger = 0, cuts = rng.Next(0, 120);
                for (int k = 0; k < cuts; k++)
                {
                    Steps++;
                    int g = RM_WebworkSiegeKernel.YieldGranted(ledger, cap, per);
                    if (g < 0 || g > Math.Max(0, per)) { fails.Add($"YieldGranted({ledger},{cap},{per}) = {g}"); break; }
                    ledger += g;
                }
                if (ledger > Math.Max(0, cap)) fails.Add($"siege yielded {ledger} > cap {cap}");
                if (cap > 0 && per > 0 && cuts * per >= cap && ledger != cap) fails.Add($"enough cuts ({cuts}x{per}) but yielded {ledger} of cap {cap}");
                if (cap > 0 && per > 0 && ledger == cap) SiegeCapHit++;

                float hours = (float)(rng.NextDouble() * 80);
                int dt = RM_WebworkSiegeKernel.CocoonDeathTicks(hours), inside = rng.Next(0, 250000);
                bool kills = RM_WebworkSiegeKernel.CocoonKills(inside, hours);
                if (kills != (inside >= dt)) fails.Add("CocoonKills mismatch");
                if (RM_WebworkSiegeKernel.CocoonKills(dt - 1, hours) || !RM_WebworkSiegeKernel.CocoonKills(dt, hours)) fails.Add("cocoon deadline off by one");
                if (Math.Abs(dt - Math.Max(2500, Math.Round(Math.Max(1f, hours) * 2500))) > 1) fails.Add($"CocoonDeathTicks({hours}) = {dt}");
                if (kills) SiegeCocoonKills++;
                if (fails.Count > 20) break;
            }
            // the shipped default: a day
            if (RM_WebworkSiegeKernel.CocoonDeathTicks(24f) != 60000) fails.Add("shipped 24 h is not one game day");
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
                ("relay", () => Relay(N(4000), S(1))),
                ("tables", () => Tables(Math.Max(1, N(100)), S(1))),
                ("webnet", () => WebNet(N(3000), S(1))),
                ("resale", () => Resale(N(4000), S(1))),
                ("siege", () => Siege(N(6000), S(1))),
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
            if (only == null || only == "relay")
            {
                Console.WriteLine($"relay reached: lays {Lays}, dying-nest checks {Dying}");
                if (!oneSeed.HasValue && scale >= 1 && (Lays == 0 || Dying == 0)) { Console.WriteLine("FAIL relay fuzz never reached a path (blind)"); ok = false; }
            }
            if (only == null || only == "webnet")
            {
                Console.WriteLine($"webnet reached: sites {NetSites}, edges {NetEdges}, cable cells {NetCables}, carpet cells {NetCarpet}, cramped maps {NetCramped}");
                if (!oneSeed.HasValue && scale >= 1 && (NetSites == 0 || NetEdges == 0 || NetCables == 0 || NetCarpet == 0 || NetCramped == 0)) { Console.WriteLine("FAIL webnet fuzz never reached a path (blind)"); ok = false; }
            }
            if (only == null || only == "resale")
            {
                Console.WriteLine($"resale reached: stocked {ResaleStocked}, refused {ResaleRefused}");
                if (!oneSeed.HasValue && scale >= 1 && (ResaleStocked == 0 || ResaleRefused == 0)) { Console.WriteLine("FAIL resale fuzz never reached a path (blind)"); ok = false; }
            }
            if (only == null || only == "siege")
            {
                Console.WriteLine($"siege reached: eligible {SiegeEligible}, refused {SiegeRefused}, cap reached {SiegeCapHit}, cocoon kills {SiegeCocoonKills}");
                if (!oneSeed.HasValue && scale >= 1 && (SiegeEligible == 0 || SiegeRefused == 0 || SiegeCapHit == 0 || SiegeCocoonKills == 0)) { Console.WriteLine("FAIL siege fuzz never reached a path (blind)"); ok = false; }
            }
            Console.WriteLine($"webwork fuzz: {Cases} cases, {Steps} steps, {sw.Elapsed.TotalSeconds:F2}s total -> {(ok ? "OK" : "FAILED")}");
            return ok;
        }
    }
}
