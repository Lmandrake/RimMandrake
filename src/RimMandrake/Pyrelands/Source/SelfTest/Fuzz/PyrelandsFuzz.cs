// Approach B for Pyrelands: seeded fuzz over the Verse-free kernels the mods call (../../Kernel/*.cs, plus FurnaceWarmthMath.cs):
//   burn     the burn-line map component driven exactly as MapComponent_BurnLine / PyrelandsFireFront drive it (measure cadence and
//            centroid, the history ring, the arson-debt book, the standing-burn keep-alive clock, the fire-front clock), with the Tribes
//            incidents on top: FireRaid (gate, goodwill plan, points, debt collected) and FlameHarvest (minimum fires); front line
//            geometry; the rite gates. This is where the arson-debt and minimum-fire bars are proven
//   furnace  the thermal-charge step, the world herd's three-leg cycle, the nearest-tile search vs brute force, biome routing against
//            the real name lists, the bed-ignition rest clock, size ratio, hawk cooldown, the warmth maths
//   eco      biome placement score, ash-fall rate and attempts, the once-per-fire roll set, terrain-family predicates, gates, list parser
//   hawk     the fire-hawk's sortie pick: 54-cell scan, carry anywhere on the map to the largest easily found fuel, nothing without fire or fuel
//   units    tuning-file relationships (read from PyrelandsTuning.cs itself) and exhaustive truth tables
// A failing action sequence is shrunk (delta debugging) and printed as `family seed N: message | actions`.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;

namespace RimMandrake.Pyrelands.Fuzz
{
    internal sealed class Tun
    {
        private readonly Dictionary<string, double> v = new Dictionary<string, double>();
        private readonly Dictionary<string, string[]> arrays = new Dictionary<string, string[]>();

        public static Tun Load(string path)
        {
            var t = new Tun();
            string text = Regex.Replace(File.ReadAllText(path), @"//[^\n]*", "");
            var pending = new List<KeyValuePair<string, string>>();
            foreach (Match m in Regex.Matches(text, @"public\s+const\s+(?:float|int)\s+(\w+)\s*=\s*([^;]+);"))
            {
                string expr = m.Groups[2].Value.Trim();
                string num = expr.TrimEnd('f', 'F');
                if (double.TryParse(num, NumberStyles.Float, CultureInfo.InvariantCulture, out double d)) t.v[m.Groups[1].Value] = d;
                else pending.Add(new KeyValuePair<string, string>(m.Groups[1].Value, expr));
            }
            foreach (var p in pending)
            {
                if (t.v.TryGetValue(p.Value, out double d)) t.v[p.Key] = d;
                else throw new Exception("PyrelandsTuning.cs: cannot evaluate " + p.Key + " = " + p.Value);
            }
            foreach (Match m in Regex.Matches(text, @"public\s+static\s+readonly\s+string\[\]\s+(\w+)\s*=\s*\{([^}]*)\}\s*;"))
                t.arrays[m.Groups[1].Value] = Regex.Matches(m.Groups[2].Value, "\"([^\"]+)\"").Cast<Match>().Select(x => x.Groups[1].Value).ToArray();
            return t;
        }

        public float F(string n) { if (!v.TryGetValue(n, out double d)) throw new Exception("PyrelandsTuning.cs has no constant " + n); return (float)d; }
        public int I(string n) { if (!v.TryGetValue(n, out double d)) throw new Exception("PyrelandsTuning.cs has no constant " + n); return (int)d; }
        public string[] A(string n) { if (!arrays.TryGetValue(n, out string[] a)) throw new Exception("PyrelandsTuning.cs has no string array " + n); return a; }
        public bool Has(string n) => v.ContainsKey(n);
        public int Count => v.Count;
    }

    internal static class PyrelandsFuzz
    {
        public static long Cases, Steps;
        private static Tun T;
        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }

        /// <summary>RIMMANDRAKE_FIX_PYRE_BURN_HISTORY_PROBE_COUNTS_BEFORE_IT_PRUNES: ProbeHistory (ProbeBurnHistory's read) over the
        /// whole range a map's history can be in when the probe runs. Varies: ring length 0..240 (BurnHistoryKeepTicks /
        /// BurnHistoryIntervalTicks = 600000 / 2500, the longest ring RecordHistory keeps), spacing 2500..5500 (RecordHistory adds
        /// at most one sample per interval), age of the newest sample 0..1.4M ticks (a fresh burn to three weeks fireless, dense
        /// within 2 interval of every prune edge), now up to 60M (16 game years), ticksAgo in {-1, 0, 1, the herd lag 120000,
        /// keep - 1, keep, keep + 1, random}. Regimes: empty before, nothing pruned, part pruned, all pruned. Left out: a record
        /// during the probe (one thread). Invariants: never throws; the summary is the pruned lists'; agoAt is the newest sample
        /// at least ticksAgo old and equals IndexAgoPruned (BurnCenterAgo's read) on the same history.</summary>
        internal static void ProbeHistorySweep()
        {
            const int keep = 600000, interval = 2500;
            var r = new Random(1122);
            long cases = 0, empty0 = 0, none = 0, part = 0, all = 0, agoHits = 0;
            int[] agos = { -1, 0, 1, 120000, keep - 1, keep, keep + 1 };
            for (int c = 0; c < 40000; c++)
            {
                int len = c % 7 == 0 ? 0 : (c % 5 == 0 ? keep / interval : r.Next(1, keep / interval + 1));
                var ticks = new List<int>(); var cells = new List<int>();
                int t = r.Next(0, 60000000 - 4 * keep);
                for (int k = 0; k < len; k++) { ticks.Add(t); cells.Add(k); t += interval + (c % 3 == 0 ? 0 : r.Next(0, 3001)); }
                int span = len > 0 ? ticks[len - 1] - ticks[0] : 0;
                int newestAge;
                switch (c % 4)
                {
                    case 0: newestAge = r.Next(0, 1400001); break;
                    case 1: newestAge = Math.Max(0, keep - span + r.Next(-2 * interval, 2 * interval + 1)); break;   // edge: oldest at keep
                    case 2: newestAge = keep + r.Next(-2 * interval, 2 * interval + 1); break;                          // edge: newest at keep
                    default: newestAge = 700000; break;                                                                   // the visit-5 case
                }
                int now = (len > 0 ? ticks[len - 1] : t) + newestAge;
                int ticksAgo = c % 8 < agos.Length ? agos[c % 8] : r.Next(-5, keep + 2 * interval);
                var expect = new List<int>();
                foreach (int x in ticks) if (now - x <= keep) expect.Add(x);
                var tk2 = new List<int>(ticks); var cl2 = new List<int>(cells);
                int samples, oldest, newest, newestAt, agoAt;
                try { agoAt = RM_BurnKernel.ProbeHistory(ticks, cells, now, keep, ticksAgo, out samples, out oldest, out newest, out newestAt); }
                catch (Exception ex) { throw new Exception($"ProbeHistory threw {ex.GetType().Name} (len {len}, newest age {newestAge}, ticksAgo {ticksAgo})"); }
                string at = $" (case {c}: len {len}, newest age {newestAge}, ticksAgo {ticksAgo})";
                Check(samples == expect.Count && ticks.Count == samples && cells.Count == samples, "ProbeHistory samples is not the pruned count" + at);
                Check(newestAt == samples - 1, "ProbeHistory newestAt is not the last pruned index" + at);
                Check(samples == 0 ? oldest == -1 && newest == -1 : oldest == expect[0] && newest == expect[samples - 1], "ProbeHistory oldest/newest are not the pruned ends" + at);
                Check(samples == 0 || cells[newestAt] == len - 1, "ProbeHistory's newest cell is not the newest sample's" + at);
                int cutoff = now - ticksAgo, want = -1;
                for (int i = expect.Count - 1; i >= 0; i--) if (expect[i] <= cutoff) { want = i; break; }
                Check(agoAt == want, $"ProbeHistory agoAt {agoAt}, newest sample at least ticksAgo old is {want}" + at);
                Check(agoAt == RM_BurnKernel.IndexAgoPruned(tk2, cl2, now, keep, ticksAgo), "ProbeHistory disagrees with IndexAgoPruned (BurnCenterAgo's read)" + at);
                cases++;
                if (len == 0) empty0++; else if (samples == len) none++; else if (samples == 0) all++; else part++;
                if (agoAt >= 0) agoHits++;
            }
            {   // the visit-5 reading exactly: a full ring, backdated 700000 (BackdateBurnHistory), probed at ticksAgo 0
                var vt = new List<int>(); var vc = new List<int>();
                for (int k = 0; k < keep / interval; k++) { vt.Add(1000000 + k * interval); vc.Add(k); }
                int now = vt[vt.Count - 1] + 1;
                RM_BurnKernel.BackdateHistory(vt, 700000);
                int s, o, nw, na;
                int a = RM_BurnKernel.ProbeHistory(vt, vc, now, keep, 0, out s, out o, out nw, out na);
                Check(s == 0 && o == -1 && nw == -1 && na == -1 && a == -1, $"visit-5 case: a history backdated past keep reads samples={s} newestAt={na} agoAt={a}, not empty");
            }
            Console.WriteLine($"burn history probe sweep: {cases} cases read (empty before {empty0}, none pruned {none}, part pruned {part}, all pruned {all}; an anchor in {agoHits}), worst: 0 throws (limit 0), 0 wrong summaries (limit 0)");
            Check(empty0 > 0 && none > 0 && part > 0 && all > 0 && agoHits > 0 && agoHits < cases, "burn history probe sweep is blind to a regime");
        }

        internal static List<X> Shrink<X>(List<X> acts, Func<List<X>, bool> fails)
        {
            var cur = new List<X>(acts);
            for (int chunk = Math.Max(1, cur.Count / 2); chunk >= 1; chunk /= 2)
            {
                bool progress = true;
                while (progress)
                {
                    progress = false;
                    for (int i = 0; i + chunk <= cur.Count; i++)
                    {
                        var trial = new List<X>(cur);
                        trial.RemoveRange(i, chunk);
                        if (fails(trial)) { cur = trial; progress = true; break; }
                    }
                }
            }
            return cur;
        }

        internal struct Act
        {
            public int kind, a, b, c;
            public string[] names;
            public override string ToString() { return names[kind] + "(" + a + "," + b + "," + c + ")"; }
        }

        private static List<string> RunFamily(string name, int n, int baseSeed, Func<int, List<Act>> gen, Func<int, List<Act>, string> run)
        {
            var fails = new List<string>();
            for (int k = 0; k < n && fails.Count < 5; k++)
            {
                int seed = baseSeed + k;
                var acts = gen(seed);
                Cases++;
                string err = run(seed, acts);
                if (err == null) continue;
                var min = Shrink(acts, t => run(seed, t) != null);
                fails.Add($"{name} seed {seed}: {run(seed, min)} | {string.Join(" ", min)}");
            }
            return fails;
        }

        private static List<string> RunSeeded(string name, int n, int baseSeed, Action<Random> body)
        {
            return RunSeeded(name, n, baseSeed, 0, body);
        }

        // A sub-family runs at familySeed + offset; the printed seed is the FAMILY seed (offset removed), so `--fuzz-seed N`
        // (which replaces the family seed and re-adds the offset) replays exactly the failing case.
        private static List<string> RunSeeded(string name, int n, int familySeed, int offset, Action<Random> body)
        {
            var fails = new List<string>();
            for (int k = 0; k < n && fails.Count < 5; k++)
            {
                int seed = familySeed + offset + k;
                Cases++;
                try { body(new Random(seed * 7919 + 13)); }
                catch (Exception e) { fails.Add($"{name} seed {familySeed + k}: {e.Message}"); }
            }
            return fails;
        }

        // ════════════════════════ burn ════════════════════════
        private static readonly string[] BurnNames = { "Ticks", "AddFire", "Extinguish", "Attach", "ClearFires", "ToggleBurnLine", "ToggleClock", "ToggleMaster", "SetThreshold", "TryRaid", "TryHarvest", "SetTribes", "ReseedAlways" };
        public static long Measures, DebtRises, DebtDecays, ReseedAttempts, ReseedSuccess, FrontsFired, FrontsArmed, RaidsFired, RaidInsults, RaidRefused, RaidGated, HarvestsAllowed, HarvestsRefused, HistorySamples, LivenessChecks;
        public static int HistoryMaxLen;

        private sealed class FireM { public int x, z; public bool attached; public int inst; }

        private sealed class BurnSim
        {
            public Tun T; public Random rng; public int now, mapId;
            public List<FireM> fires = new List<FireM>();
            public bool burnLine = true, clockOn = true, master = true, reseedAlways;
            public float debt; public int ticksSince, lastReseed = -99999, fireCount, cx, cz; public bool centerValid;
            public List<int> hTicks = new List<int>(), hCells = new List<int>();
            public int nextFront = -1;
            // incident model
            public bool present = true, permanentEnemy, arsonOn = true, harvestOn = true; public int goodwill; public float threshold = 400f;
            // spec
            public double specDebt; public int specQuiet; public int specLastReseed = -99999;
            public int armedAt = -1, armDelay, lastFireSeenTick = 0, playerChecks;
            public bool wasDisabled = true; public int quietAtEnable;
            public string err;
            public int tickInterval;

            public void Fail(string m) { if (err == null) err = m; }
            public bool Hostile { get { return permanentEnemy || goodwill <= -75; } }
            public bool HasGoodwill { get { return !permanentEnemy; } }

            public void Step()
            {
                now++;
                Steps++;
                if (!RM_BurnKernel.MeasureDue(now, mapId, tickInterval)) return;
                if ((now + mapId) % tickInterval != 0) Fail("MeasureDue true off the cadence");
                if (!master) { Front(); return; } // the mod still tells the clock it is off
                Measure();   // the mod measures under the master gate alone (GPT deep review 2026-10-22 #3)
                if (burnLine) { Accrue(); Keep(); }
                Front();
            }

            private void Measure()
            {
                int c = 0, sx = 0, sz = 0;
                foreach (FireM f in fires) if (!f.attached) { c++; sx += f.x; sz += f.z; }
                fireCount = c;
                centerValid = RM_BurnKernel.Centroid(sx, sz, c, out cx, out cz);
                Measures++;
                Check(centerValid == (c > 0), "centroid validity != any free fire");
                if (c > 0)
                {
                    Check(cx == sx / c && cz == sz / c, "centroid != integer mean");
                    int minX = fires.Where(f => !f.attached).Min(f => f.x), maxX = fires.Where(f => !f.attached).Max(f => f.x);
                    int minZ = fires.Where(f => !f.attached).Min(f => f.z), maxZ = fires.Where(f => !f.attached).Max(f => f.z);
                    Check(cx >= minX && cx <= maxX && cz >= minZ && cz <= maxZ, "centroid outside the fires' bounding box");
                    lastFireSeenTick = now;
                }
                Check(RM_BurnKernel.AnyBurn(fireCount, centerValid) == (c > 0), "AnyBurn");
                if (centerValid)
                {
                    int before = hTicks.Count;
                    bool added = RM_BurnKernel.RecordHistory(hTicks, hCells, now, cx * 10000 + cz, 2500, 600000);
                    if (added) HistorySamples++;
                    HistoryMaxLen = Math.Max(HistoryMaxLen, hTicks.Count);
                    Check(hTicks.Count == hCells.Count, "history ticks and cells out of step");
                    for (int i = 1; i < hTicks.Count; i++) Check(hTicks[i] - hTicks[i - 1] >= 2500, "history samples closer than the interval");
                    // pruned when a sample is ADDED (relative to that tick); between samples the oldest may be one interval past it
                    Check(hTicks.Count == 0 || now - hTicks[0] <= 600000 + (added ? 0 : 2500), "history keeps a sample past the horizon");
                    Check(hTicks.Count <= 600000 / 2500 + 1, "history ring longer than its horizon allows");
                    Check(!added || hTicks[hTicks.Count - 1] == now, "an added sample is not the newest");
                }
            }

            private void Accrue()
            {
                int player = 0;
                foreach (FireM f in fires) if (!f.attached && RM_BurnKernel.PlayerAttributed(f.inst != 0, f.inst != 3, f.inst == 1)) player++;
                int specPlayer = fires.Count(f => !f.attached && f.inst == 1);
                Check(player == specPlayer, $"player-attributed fires {player}, spec {specPlayer}");
                float cap = T.F("ArsonDebtCap"), per = T.F("ArsonDebtPerPlayerFirePerCheck"), dec = T.F("ArsonDebtDecayPerCheck");
                float was = debt;
                debt = RM_BurnKernel.ArsonStep(debt, player, per, cap, dec);
                if (player > 0) { specDebt = Math.Min(cap, specDebt + player * (double)per); DebtRises++; playerChecks++; }
                else { if (specDebt > 0) { specDebt = Math.Max(0.0, specDebt - dec); if (specDebt < was) DebtDecays++; } playerChecks = 0; }
                Check(Math.Abs(debt - specDebt) < 1e-3, $"arson debt {debt}, spec {specDebt}");
                Check(debt >= 0f && debt <= cap, "arson debt outside [0, cap]");
                if (player == 0) Check(debt <= was, "debt rose with no player-attributed fire");
            }

            private void Keep()
            {
                int quiet = T.I("StandingBurnQuietTicks"), retry = T.I("StandingBurnRetryTicks");
                var d = RM_BurnKernel.KeepAlive(fireCount, ref ticksSince, tickInterval, quiet, now, lastReseed, retry);
                RM_ReseedDecision spec;
                if (fireCount > 0) { specQuiet = 0; quietAtEnable = 0; spec = RM_ReseedDecision.FiresPresent; }
                else
                {
                    specQuiet += tickInterval;
                    spec = specQuiet < quiet ? RM_ReseedDecision.Quiet : now - specLastReseed < retry ? RM_ReseedDecision.Retry : RM_ReseedDecision.Reseed;
                }
                Check(d == spec, $"keep-alive {d}, spec {spec} (quiet {specQuiet}, since last attempt {now - specLastReseed})");
                Check(ticksSince == specQuiet, "quiet clock drifted");
                if (d == RM_ReseedDecision.Reseed)
                {
                    Check(fireCount == 0, "reseeded with fires present");
                    Check(now - specLastReseed >= retry, "two reseed attempts inside the retry window");
                    lastReseed = now; specLastReseed = now; ReseedAttempts++;
                    if (reseedAlways || rng.Next(100) < 40)
                    {
                        ticksSince = 0; specQuiet = 0; ReseedSuccess++;
                        fires.Add(new FireM { x = rng.Next(250), z = rng.Next(250), inst = 0 });
                    }
                }
                // measured (burn line on) quiet time only: while the burn line is switched off nothing is watching
                if (reseedAlways && fireCount == 0 && specQuiet > Math.Max(quiet, quietAtEnable) + retry + 2 * tickInterval)
                    Fail($"the standing burn stayed out for {specQuiet} measured ticks although every reseed succeeds");
            }

            private void Front()
            {
                float min = T.F("FireFrontMinDays"), max = T.F("FireFrontMaxDays");
                bool enabled = master && clockOn;
                int sched = -1;
                int prevNext = nextFront;
                var act = RM_BurnKernel.FrontTick(ref nextFront, now, enabled, () => { sched = RM_BurnKernel.ScheduleTicks(min, max, (float)rng.NextDouble(), 60000); return sched; });
                if (!enabled)
                {
                    Check(act == RM_FrontAction.Disabled && nextFront == -1, "a disabled clock is not re-armed to -1");
                    wasDisabled = true;
                    return;
                }
                if (wasDisabled) { Check(act == RM_FrontAction.Armed, "re-enabling the clock did not just arm it (" + act + ")"); wasDisabled = false; }
                if (act == RM_FrontAction.Armed || act == RM_FrontAction.Fire)
                {
                    Check(sched >= (int)Math.Round(min * 60000) && sched <= (int)Math.Round(max * 60000), $"front scheduled {sched} ticks out, outside {min}..{max} days");
                    Check(nextFront == now + sched, "next front tick != now + schedule");
                    if (act == RM_FrontAction.Fire)
                    {
                        FrontsFired++;
                        Check(prevNext >= 0 && now >= prevNext, "front fired before it was due");
                        Check(now - prevNext < tickInterval, $"front fired {now - prevNext} ticks late (cadence {tickInterval})");
                        Check(armedAt >= 0 && now - armedAt >= armDelay, "front fired inside its delay");
                    }
                    else FrontsArmed++;
                    armedAt = now; armDelay = sched;
                }
                else
                {
                    Check(act == RM_FrontAction.Wait && now < nextFront, "Wait without a future front");
                    Check(sched == -1, "the schedule was rolled while waiting");
                }
            }

            public void TryRaid()
            {
                float cap = T.F("ArsonDebtCap");
                bool can = RM_BurnKernel.RaidCanFire(arsonOn, true, true, debt, threshold, cap, present, Hostile, HasGoodwill);
                bool spec = arsonOn && debt >= Math.Min(threshold, cap) && present && (Hostile || HasGoodwill);
                Check(can == spec, $"RaidCanFire {can}, spec {spec} (debt {debt}, threshold {threshold}, cap {cap}, hostile {Hostile}, goodwill-capable {HasGoodwill})");
                // liveness: persistent player fire for long enough puts the debt at the cap, and then the raid MUST be on offer
                float per = T.F("ArsonDebtPerPlayerFirePerCheck");
                if (arsonOn && present && (Hostile || HasGoodwill) && playerChecks * per >= cap + per && fires.Any(f => !f.attached && f.inst == 1) && master && burnLine)
                {
                    LivenessChecks++;
                    Check(can, $"persistent arson (debt {debt} of cap {cap}) cannot trigger a raid at threshold {threshold}");
                }
                if (!can) { RaidGated++; return; }
                var plan = RM_BurnKernel.RaidPlan(present, Hostile, HasGoodwill);
                var specPlan = !present ? RM_RaidPlan.Refuse : Hostile ? RM_RaidPlan.RaidNow : HasGoodwill ? RM_RaidPlan.InsultFirst : RM_RaidPlan.Refuse;
                Check(plan == specPlan, $"RaidPlan {plan}, spec {specPlan}");
                if (plan == RM_RaidPlan.Refuse) { RaidRefused++; return; }
                if (plan == RM_RaidPlan.InsultFirst)
                {
                    Check(!Hostile && HasGoodwill, "insulted a faction that is already hostile or has no goodwill");
                    goodwill += T.I("FireRaidGoodwillHit"); RaidInsults++;
                    if (!RM_BurnKernel.RaidAfterInsult(Hostile)) { Check(!Hostile, "RaidAfterInsult said no to a hostile faction"); return; }
                }
                Check(Hostile, "a raid with a faction that is not hostile");
                float def = 100f + rng.Next(2000);
                float pts = rng.Next(3) == 0 ? 0f : rng.Next(2000);
                float used = RM_BurnKernel.RaidPoints(pts, pts <= 0f ? def : 0f, T.F("FireRaidPointsFactor"), T.F("FireRaidPointsMin"));
                float want = Math.Max(T.F("FireRaidPointsMin"), (pts <= 0f ? def : pts) * T.F("FireRaidPointsFactor"));
                Check(used == want && used >= T.F("FireRaidPointsMin"), $"raid points {used}, spec {want}");
                Check(debt >= Math.Min(threshold, cap), "a raid with the debt below the threshold");
                debt = 0f; specDebt = 0; playerChecks = 0; RaidsFired++;
                Check(!RM_BurnKernel.RaidCanFire(arsonOn, true, true, debt, threshold, cap, present, Hostile, HasGoodwill), "the debt was collected but the raid is still on offer");
            }

            public void TryHarvest(int minFires)
            {
                bool any = fireCount > 0 && centerValid;
                bool can = RM_BurnKernel.HarvestCanFire(harvestOn, true, true, any, fireCount, minFires, present, Hostile);
                bool spec = harvestOn && any && fireCount >= minFires && present && !Hostile;
                Check(can == spec, $"HarvestCanFire {can}, spec {spec} (fires {fireCount}, min {minFires}, hostile {Hostile})");
                if (can) HarvestsAllowed++; else HarvestsRefused++;
                // the boundary: exactly minFires standing fires allow it, one fewer does not
                Check(RM_BurnKernel.HarvestCanFire(true, true, true, true, minFires, minFires, true, false) && !RM_BurnKernel.HarvestCanFire(true, true, true, true, minFires - 1, minFires, true, false), "harvest minimum-fires boundary");
            }
        }

        private static List<Act> GenBurn(int seed)
        {
            var r = new Random(seed * 101 + 3);
            var acts = new List<Act>();
            int n = 12 + r.Next(60);
            for (int i = 0; i < n; i++)
            {
                int k = r.Next(100);
                int kind = k < 33 ? 0 : k < 45 ? 1 : k < 48 ? 2 : k < 50 ? 3 : k < 52 ? 4 : k < 55 ? 5 : k < 58 ? 6 : k < 60 ? 7 : k < 68 ? 8 : k < 84 ? 9 : k < 92 ? 10 : k < 97 ? 11 : 12;
                int ticks = r.Next(6) == 0 ? 1 + r.Next(600000) : 1 + r.Next(6000);
                acts.Add(new Act { kind = kind, a = kind == 0 ? ticks : r.Next(100000), b = r.Next(250), c = kind == 1 && r.Next(2) == 0 ? 1 : r.Next(4), names = BurnNames });
            }
            if (r.Next(3) != 0)
            {
                // a persistent arsonist: a player fire, a long wait, then the incidents
                acts.Insert(0, new Act { kind = 1, a = 10, b = 10, c = 1, names = BurnNames });
                acts.Insert(1, new Act { kind = 0, a = 100000 + r.Next(300000), names = BurnNames });
                acts.Insert(2, new Act { kind = 9, names = BurnNames });
                acts.Insert(3, new Act { kind = 10, a = r.Next(50), names = BurnNames });
            }
            return acts;
        }

        private static string RunBurn(int seed, List<Act> acts)
        {
            var s = new BurnSim { T = T, rng = new Random(seed ^ 0xB0A7), mapId = seed % 7, tickInterval = T.I("BurnWatchIntervalTicks") };
            try
            {
                foreach (Act a in acts)
                {
                    switch (a.kind)
                    {
                        case 0: for (int k = 0; k < a.a && s.err == null; k++) s.Step(); break;
                        case 1: s.fires.Add(new FireM { x = a.a % 250, z = a.b % 250, inst = a.c }); break;
                        case 2: if (s.fires.Count > 0) s.fires.RemoveAt(a.a % s.fires.Count); break;
                        case 3: if (s.fires.Count > 0) s.fires[a.a % s.fires.Count].attached = true; break;
                        case 4: s.fires.Clear(); break;
                        case 5: s.burnLine = a.a % 2 == 0; break;
                        case 6: s.clockOn = a.a % 2 == 0; break;
                        case 7: s.master = a.a % 3 != 0; break;
                        case 8: s.threshold = 100f + a.a % 1901; break;
                        case 9: s.TryRaid(); break;
                        case 10: s.TryHarvest(1 + a.a % 50); break;
                        case 11: s.permanentEnemy = a.a % 5 == 0; s.present = a.a % 7 != 0; s.goodwill = -a.b % 160 + 40; break;
                        case 12: s.reseedAlways = a.a % 2 == 0; if (s.reseedAlways) s.quietAtEnable = s.specQuiet; break;
                    }
                    if (s.err != null) return s.err + " @tick " + s.now;
                }
                return null;
            }
            catch (Exception e) { return e.Message + " @tick " + s.now; }
        }

        private static long Sq(long v) { return v * v; }

        /// <summary>The wind-probe table the Python whole-map model (pyre_burn_sim.wind_probes) also computes: 144 bearings x 8
        /// rolls x 2 side rolls at reach 2. selftest_pyrelands_burn_ecology.py asserts the same number, so the model's wind step
        /// is this kernel's, cell for cell.</summary>
        internal const long WindProbeChecksum = 181470088L;

        internal static long WindProbeTable()
        {
            long h = 0;
            int[] wx = new int[6], wz = new int[6];
            for (int b10 = 0; b10 < 3600; b10 += 25)
                for (int r8 = 0; r8 < 8; r8++)
                    foreach (float r2 in new[] { 0.25f, 0.75f })
                    {
                        RM_BurnKernel.WindProbes(b10 / 10f, r8 / 8f, r2, 2, wx, wz);
                        for (int i = 0; i < 6; i++) h = (h * 31 + (wx[i] + 5) * 11 + (wz[i] + 5)) % 1000000007L;
                    }
            return h;
        }

        /// <summary>The carry-plan table the Python model (pyre_burn_sim.carry_plan_checksum) also computes: 1,200 LCG-drawn
        /// 17 x 17 neighbourhoods (bare, fuel, burning, burned lately), bearings on a 7.5-degree step, exact-binary rolls, reach 2,
        /// HealReach. selftest_pyrelands_burn_front_lanes.py asserts the same number, so the model's carry and gap heal are this
        /// kernel's (RIMMANDRAKE_WIDEN_PYRE_FIRE_TRAILS_RUN_AS_RULER_STRAIGHT_LANES).</summary>
        internal const long CarryPlanChecksum = 414964797L;

        internal static long CarryPlanTable()
        {
            long h = 0;
            int[] ox = new int[2], oz = new int[2];
            for (int c = 0; c < 1200; c++)
            {
                long x = 12345 + c;
                var grid = new int[17, 17];
                for (int dz = -8; dz <= 8; dz++)
                    for (int dx = -8; dx <= 8; dx++)
                    {
                        x = (x * 1103515245L + 12345L) & 0x7fffffffL;
                        grid[dx + 8, dz + 8] = (int)((x >> 8) % 100);
                    }
                float bearing = (c * 75 % 3600) / 10f;
                float r1 = (c * 3 % 8) / 8f, r2 = (2 * (c * 5 % 8) + 1) / 16f, rs = (2 * (c * 7 % 4) + 1) / 8f;
                Func<int, int, int> at = (dx, dz) => dx < -8 || dx > 8 || dz < -8 || dz > 8 ? -1 : grid[dx + 8, dz + 8];
                int n = RM_BurnKernel.CarryPlan(bearing, r1, r2, rs, 2, RM_BurnKernel.HealReach,
                    (dx, dz) =>
                    {
                        int v = at(dx, dz);
                        if (v < 20 || v >= 80) return RM_BurnKernel.RM_CarryCell.Bare;
                        return v < 70 ? RM_BurnKernel.RM_CarryCell.Fuel : RM_BurnKernel.RM_CarryCell.Burning;
                    },
                    (dx, dz) => at(dx, dz) >= 70, ox, oz, out bool healed);
                for (int i = 0; i < n; i++) h = (h * 31 + (ox[i] + 20) * 41 + (oz[i] + 20)) % 1000000007L;
                h = (h * 31 + n * 7 + (healed ? 1 : 0)) % 1000000007L;
            }
            return h;
        }

        /// <summary>The flank table the Python model (pyre_burn_sim.flank_plan_checksum) also computes: 2,000 LCG-drawn 41 x 41
        /// neighbourhoods, the burn lying nowhere, near, on one side or all round, the fire's own cell and ground seed drawn too (negative cells
        /// included), CarryPlan then FlankPlan; and the carry age on each at the Fire pace's default, low end and high end
        /// (bar fire_catches_and_runs). selftest_pyrelands_burn_front_lanes.py asserts the same number
        /// (RIMMANDRAKE_WIDEN_PYRE_LONE_FIRE_INTO_A_FRONT).</summary>
        internal const long FlankPlanChecksum = 249717019L;

        internal static long FlankPlanTable(out int opened, out int shut)
        {
            long h = 0;
            opened = shut = 0;
            int[] ox = new int[2], oz = new int[2];
            for (int c = 0; c < 2000; c++)
            {
                long x = 54321 + c;
                var grid = new int[41, 41];
                int hx = RM_BurnKernel.Dir8X[c / 4 % 8], hz = RM_BurnKernel.Dir8Z[c / 4 % 8];
                for (int dz = -20; dz <= 20; dz++)
                    for (int dx = -20; dx <= 20; dx++)
                    {
                        x = (x * 1103515245L + 12345L) & 0x7fffffffL;
                        int v = (int)((x >> 8) % 100);
                        bool keep = c % 4 == 1 ? Math.Max(Math.Abs(dx), Math.Abs(dz)) <= 3 : c % 4 == 2 ? dx * hx + dz * hz < 0 : c % 4 == 3;
                        if (v >= 70 && !keep) v -= 60;                  // where the burn may lie: nowhere, near, one side, all round
                        grid[dx + 20, dz + 20] = v;
                    }
                float bearing = (c * 75 % 3600) / 10f;
                float r1 = (c * 3 % 8) / 8f, r2 = (2 * (c * 5 % 8) + 1) / 16f, rs = (2 * (c * 7 % 4) + 1) / 8f;
                int fx = c * 37 % 263 - 7, fz = c * 53 % 271 - 9, seed = c * 7919 + 4177;
                int bare = c % 8 == 2 ? 60 : 20;                        // thin ground: a flank there has few lanes to leave behind
                Func<int, int, int> at = (dx, dz) => dx < -20 || dx > 20 || dz < -20 || dz > 20 ? -1 : grid[dx + 20, dz + 20];
                Func<int, int, RM_BurnKernel.RM_CarryCell> cell = (dx, dz) =>
                {
                    int v = at(dx, dz);
                    if (v < bare || v >= 80) return RM_BurnKernel.RM_CarryCell.Bare;
                    return v < 70 ? RM_BurnKernel.RM_CarryCell.Fuel : RM_BurnKernel.RM_CarryCell.Burning;
                };
                Func<int, int, bool> anchor = (dx, dz) => at(dx, dz) >= 70;
                int n = RM_BurnKernel.CarryPlan(bearing, r1, r2, rs, 2, RM_BurnKernel.HealReach, cell, anchor, ox, oz, out bool healed);
                int m = RM_BurnKernel.FlankPlan(bearing, rs, fx, fz, seed, RM_BurnKernel.HealReach, cell, anchor, ox, oz, n, healed);
                if (m > n) opened++;
                if (m < n) shut++;
                for (int i = 0; i < m; i++) h = (h * 31 + (ox[i] + 20) * 41 + (oz[i] + 20)) % 1000000007L;
                h = (h * 31 + m * 7 + RM_BurnKernel.CarryAge(fx, fz, seed, 28, RM_BurnKernel.FirePacePercentDefault)) % 1000000007L;
                h = (h * 31 + RM_BurnKernel.CarryAge(fx, fz, seed, 28, RM_BurnKernel.FirePacePercentMin)) % 1000000007L;
                h = (h * 31 + RM_BurnKernel.CarryAge(fx, fz, seed, 28, RM_BurnKernel.FirePacePercentMax)) % 1000000007L;
            }
            return h;
        }

        private static List<string> Burn(int n, int seed)
        {
            if (WindProbeTable() != WindProbeChecksum)
                return new List<string> { "burn: wind probe table " + WindProbeTable() + " != the model's " + WindProbeChecksum + " (pyre_burn_sim.wind_probes and RM_BurnKernel.WindProbes disagree)" };
            if (CarryPlanTable() != CarryPlanChecksum)
                return new List<string> { "burn: carry plan table " + CarryPlanTable() + " != the model's " + CarryPlanChecksum + " (pyre_burn_sim.carry_plan and RM_BurnKernel.CarryPlan disagree)" };
            long flank = FlankPlanTable(out int opened, out int shut);
            if (flank != FlankPlanChecksum)
                return new List<string> { "burn: flank plan table " + flank + " != the model's " + FlankPlanChecksum + " (pyre_burn_sim.flank_plan and RM_BurnKernel.FlankPlan disagree)" };
            if (opened < 25 || shut < 15)
                return new List<string> { "burn: the flank table opened " + opened + " and closed " + shut + " of 2,000 (it must exercise both)" };
            var fails = RunFamily("burn", n, seed, GenBurn, RunBurn);
            fails.AddRange(RunSeeded("burn-pure", Math.Max(1, n), seed, 31, r =>
            {
                // front line geometry: exactly `width` DISTINCT cells, 8-adjacent in a row, through the origin, symmetric
                int width = 1 + r.Next(31);
                float angle = (float)(r.NextDouble() * 360.0);
                RM_BurnKernel.FrontLine(angle, width, out int[] dx, out int[] dz);
                Check(dx.Length == width && dz.Length == width, $"front line of width {width} has {dx.Length} cells");
                var seen = new HashSet<long>();
                for (int i = 0; i < width; i++) seen.Add(dx[i] * 100000L + dz[i]);
                Check(seen.Count == width, $"front line of width {width} at {angle:F1} degrees has only {seen.Count} distinct cells");
                int half = width / 2;
                Check(dx[half] == 0 && dz[half] == 0, "the front line does not pass through the origin");
                for (int i = 1; i < width; i++) Check(Math.Max(Math.Abs(dx[i] - dx[i - 1]), Math.Abs(dz[i] - dz[i - 1])) == 1, "front line cells are not 8-adjacent in a row");
                for (int i = 1; i <= half && half + i < width && half - i >= 0; i++) Check(dx[half + i] == -dx[half - i] && dz[half + i] == -dz[half - i], "front line is not symmetric about the origin");
                // the OLD construction (a unit Euclidean step truncated to cells), kept as a spec of the defect it had
                double rad = angle * Math.PI / 180.0; int lost = 0;
                var old = new HashSet<long>();
                for (int i = -half; i < width - half; i++) old.Add((int)(Math.Sin(rad) * i) * 100000L + (int)(Math.Cos(rad) * i));
                lost = width - old.Count; LegacyCellsLost += lost; LegacyWidths += width;
                // history lookups vs brute force
                var ticks = new List<int>(); var cells = new List<int>(); int t = 0;
                for (int k = 0; k < r.Next(0, 40); k++) { t += 2500 + r.Next(3000); RM_BurnKernel.RecordHistory(ticks, cells, t, k, 2500, 600000); }
                int now = t + r.Next(5000), ago = r.Next(0, 700000);
                int idx = RM_BurnKernel.HistoryIndexAgo(ticks, now, ago);
                int spec = -1;
                for (int i = 0; i < ticks.Count; i++) if (ticks[i] <= now - ago) spec = i;
                // HERD_ANCHOR_FIX_FALLS_BACK_TO_FRESH_ASH: no sample old enough is no anchor (the old spec fell back to the oldest)
                Check(idx == spec, $"history lookup {idx}, spec {spec}");
                // rite
                Check(RM_BurnKernel.RiteRoll(true, 0.32f, 0.33f) && !RM_BurnKernel.RiteRoll(true, 0.33f, 0.33f) && !RM_BurnKernel.RiteRoll(false, 0f, 1f), "RiteRoll boundary");
                for (int m = 0; m < 16; m++)   // FIRE_CLOCK_FIX_RAIDS_IGNORE_THE_SWITCH: any one switch off (the fire clock included) stops the incident
                    Check(RM_BurnKernel.TribesIncidentSwitchesOn((m & 1) != 0, (m & 2) != 0, (m & 4) != 0, (m & 8) != 0) == (m == 15), "TribesIncidentSwitchesOn table " + m);
                // RITE_HARVEST_FIX_PICKS_PAST_FULL: a full harvester wants nothing; range is measured from the rite origin.
                for (int cap = 0; cap <= 30; cap += 5)
                    for (int carried = 0; carried <= 35; carried++)
                        Check((RM_BurnKernel.RiteHarvestWanted(cap, carried) > 0) == (carried < cap), $"RiteHarvestWanted cap {cap} carried {carried}");
                Check(RM_BurnKernel.RiteHarvestInRange(45, 0, 45f) && !RM_BurnKernel.RiteHarvestInRange(46, 0, 45f) && RM_BurnKernel.RiteHarvestInRange(31, 31, 45f)
                      && !RM_BurnKernel.RiteHarvestInRange(32, 32, 45f) && !RM_BurnKernel.RiteHarvestInRange(0, 0, 0f), "RiteHarvestInRange boundary");
                // the wind carries the fire (RIMMANDRAKE_RESCUE_PYRELANDS_BLACK_RAIN_DOUSES_NEEDED_FIRE): 3 x reach distinct probes,
                // every one downwind (never sideways, never back), the nearest compass step always among the first two
                {
                    int reach = RM_BurnKernel.WindCarryReach;
                    float bearing = (float)(r.NextDouble() * 720.0 - 180.0);
                    int[] wx = new int[3 * reach], wz = new int[3 * reach];
                    RM_BurnKernel.WindProbes(bearing, (float)r.NextDouble(), (float)r.NextDouble(), reach, wx, wz);
                    double windRad = bearing * Math.PI / 180.0, ux = Math.Sin(windRad), uz = Math.Cos(windRad);
                    var seenW = new HashSet<long>();
                    double bestDot = -2;
                    for (int i = 0; i < wx.Length; i++)
                    {
                        seenW.Add(wx[i] * 1000L + wz[i]);
                        double len = Math.Sqrt(wx[i] * wx[i] + wz[i] * wz[i]);
                        Check(len > 0 && (wx[i] * ux + wz[i] * uz) / len > 0.3, $"wind probe ({wx[i]},{wz[i]}) at bearing {bearing:F1} is not downwind");
                        Check(Math.Max(Math.Abs(wx[i]), Math.Abs(wz[i])) == i / 3 + 1, "wind probes are not ordered nearest first");
                        if (i < 2) bestDot = Math.Max(bestDot, (wx[i] * ux + wz[i] * uz) / len);
                    }
                    Check(seenW.Count == wx.Length, "wind probes repeat a cell");
                    // Any chain of carries stays inside the cone the approach warning reads: every reachable cell is Downwind
                    // (a first version of the cone, 45 degrees, was refuted here: a chain on the far side reaches 67.5).
                    int px = 0, pz = 0;
                    for (int hop = 0; hop < 40; hop++)
                    {
                        RM_BurnKernel.WindProbes(bearing, (float)r.NextDouble(), (float)r.NextDouble(), reach, wx, wz);
                        int pick = r.Next(wx.Length);
                        px += wx[pick]; pz += wz[pick];
                        Check(RM_BurnKernel.Downwind(px, pz, (float)ux, (float)uz), $"a carried fire left the downwind cone at bearing {bearing:F1} after {hop + 1} hops ({px},{pz})");
                    }
                    Check(bestDot > 0.92, $"neither of the first two wind probes is the compass step nearest the bearing {bearing:F1}");
                    // one fire, one rule: vanilla's spread and the wind's carry never both run for a fire, and a carried fire is never carried again
                    // the Fire pace (bar fire_catches_and_runs): drawn past both ends of the slider, which the kernel holds to its range
                    int pace = r.Next(RM_BurnKernel.FirePacePercentMin - 100, RM_BurnKernel.FirePacePercentMax + 100);
                    int clamped = RM_BurnKernel.ClampPace(pace);
                    Check(clamped >= RM_BurnKernel.FirePacePercentMin && clamped <= RM_BurnKernel.FirePacePercentMax && (clamped == pace) == (pace >= RM_BurnKernel.FirePacePercentMin && pace <= RM_BurnKernel.FirePacePercentMax), "fire pace " + pace + " held to " + clamped);
                    Check(RM_BurnKernel.CarryTicks(RM_BurnKernel.FirePacePercentMin) == RM_BurnKernel.WindCarryTicks && RM_BurnKernel.CarryExtraTicks(RM_BurnKernel.FirePacePercentMin) == RM_BurnKernel.WindCarryExtraTicks, "the slider's low end is not 0.1.0's pace");
                    Check(RM_BurnKernel.CarryTicks(pace + 1) <= RM_BurnKernel.CarryTicks(pace) && RM_BurnKernel.CarryExtraTicks(pace + 1) <= RM_BurnKernel.CarryExtraTicks(pace), "a faster pace carries later at " + pace);
                    int age = RM_BurnKernel.CarryAge(r.Next(-20, 350), r.Next(-20, 350), r.Next(), 28, pace);
                    Check(age >= RM_BurnKernel.CarryTicks(pace) && age < RM_BurnKernel.CarryTicks(pace) + RM_BurnKernel.CarryExtraTicks(pace), "carry age " + age + " at pace " + pace);
                    for (int hp = 0; hp <= 32; hp++)
                        Check((RM_BurnKernel.CarryAge(40, 40, 5, hp, pace) == RM_BurnKernel.CarryAge(40, 40, 5, 28, pace)) == (hp > RM_BurnKernel.FuelSpentHp || RM_BurnKernel.CarryAge(40, 40, 5, 28, pace) == RM_BurnKernel.CarryTicks(pace)), "carry age at fuel " + hp);
                    for (int m = 0; m < 8; m++)
                    {
                        bool en = (m & 1) != 0, free = (m & 2) != 0, ground = (m & 4) != 0;
                        Check(RM_BurnKernel.VanillaSpreadRuns(en, free, ground) != RM_BurnKernel.WindCarryDue(en, free, ground, false, RM_BurnKernel.WindCarryTicks, RM_BurnKernel.WindCarryTicks),
                            "a fire is under both spread rules, or under neither (" + m + ")");
                        Check(!RM_BurnKernel.WindCarryDue(en, free, ground, true, int.MaxValue, 0), "a carried fire is carried again");
                        Check(!RM_BurnKernel.WindCarryDue(en, free, ground, false, age - 1, age), "a fire is carried before its time");
                    }
                    // the gap heal (RIMMANDRAKE_WIDEN_PYRE_FIRE_TRAILS_RUN_AS_RULER_STRAIGHT_LANES): on a random neighbourhood the plan
                    // lights at most the carry cell and one heal cell; the carry cell is a Fuel probe; a Burning first probe lights
                    // nothing; the heal cell is Fuel, one step beside the carry cell, never upwind of the fire; with no anchor
                    // anywhere nothing is healed (the outermost lane never heals outward)
                    {
                        var g = new Dictionary<long, int>();
                        bool noAnchor = r.Next(3) == 0;
                        Func<int, int, int> v = (ax, az) =>
                        {
                            long key = ax * 1000L + az;
                            if (!g.TryGetValue(key, out int val)) { val = r.Next(100); if (noAnchor && val >= 70) val = r.Next(70); g[key] = val; }
                            return val;
                        };
                        Func<int, int, RM_BurnKernel.RM_CarryCell> cellF = (ax, az) =>
                        {
                            int val = v(ax, az);
                            return val < 20 || val >= 80 ? RM_BurnKernel.RM_CarryCell.Bare : val < 70 ? RM_BurnKernel.RM_CarryCell.Fuel : RM_BurnKernel.RM_CarryCell.Burning;
                        };
                        int[] ox = new int[2], oz = new int[2];
                        float rs = (float)r.NextDouble();
                        float r1 = (float)r.NextDouble(), r2 = (float)r.NextDouble();
                        int planned = RM_BurnKernel.CarryPlan(bearing, r1, r2, rs, reach, RM_BurnKernel.HealReach, cellF, (ax, az) => v(ax, az) >= 70, ox, oz, out bool healed);
                        RM_BurnKernel.WindProbes(bearing, r1, r2, reach, wx, wz);
                        Check(planned >= 0 && planned <= 2 && healed == (planned == 2), "carry plan lit " + planned + " cells, healed " + healed);
                        if (cellF(wx[0], wz[0]) == RM_BurnKernel.RM_CarryCell.Burning) Check(planned == 0, "a carry whose first probe burns lit a cell (no merge)");
                        if (planned >= 1)
                        {
                            Check(cellF(ox[0], oz[0]) == RM_BurnKernel.RM_CarryCell.Fuel, "the carry cell is not fuel");
                            bool isProbe = false;
                            for (int i = 0; i < wx.Length; i++) isProbe |= wx[i] == ox[0] && wz[i] == oz[0];
                            Check(isProbe, "the carry cell is not one of the wind probes");
                        }
                        if (planned == 2)
                        {
                            Check(cellF(ox[1], oz[1]) == RM_BurnKernel.RM_CarryCell.Fuel, "the heal cell is not fuel");
                            Check(Math.Max(Math.Abs(ox[1] - ox[0]), Math.Abs(oz[1] - oz[0])) == 1, "the heal cell is not beside the carry cell");
                            double bn = ((bearing % 360.0) + 360.0) % 360.0;
                            int cn = (int)Math.Floor(bn / 45.0 + 0.5) % 8;
                            Check(ox[1] * RM_BurnKernel.Dir8X[cn] + oz[1] * RM_BurnKernel.Dir8Z[cn] >= 0, "the heal cell lies behind the fire's own row");
                            Check(!noAnchor, "a gap was healed with no anchor anywhere");
                        }
                        Check(RM_BurnKernel.RecentBurn(true, -1, 0, 0) && RM_BurnKernel.RecentBurn(false, 100, 60100, 60000)
                              && !RM_BurnKernel.RecentBurn(false, 100, 60101, 60000) && !RM_BurnKernel.RecentBurn(false, -1, 5, 60000), "RecentBurn boundary");
                    }
                    // the wind blows the way yesterday's fire walked in
                    for (int e = 0; e < 4; e++)
                    {
                        RM_BurnKernel.ScarEdgeFrame(e, 0.5f, 100, 100, out _, out _, out int enx, out int enz);
                        double wr = RM_BurnKernel.WindFromScarEdge(e) * Math.PI / 180.0;
                        Check((int)Math.Round(Math.Sin(wr)) == enx && (int)Math.Round(Math.Cos(wr)) == enz, "the wind does not blow inward from scar edge " + e);
                    }
                    // the burn's address is a cell that burns
                    int nf = 1 + r.Next(12);
                    var fx = new List<int>(); var fz = new List<int>(); int sxs = 0, szs = 0;
                    for (int i = 0; i < nf; i++) { fx.Add(r.Next(250)); fz.Add(r.Next(250)); sxs += fx[i]; szs += fz[i]; }
                    int at = RM_BurnKernel.NearestToCentroid(fx, fz, sxs / nf, szs / nf);
                    Check(at >= 0 && at < nf, "NearestToCentroid is not one of the fires");
                    for (int i = 0; i < nf; i++)
                        Check(Sq(fx[at] - sxs / nf) + Sq(fz[at] - szs / nf) <= Sq(fx[i] - sxs / nf) + Sq(fz[i] - szs / nf), "NearestToCentroid is not the nearest");
                    Check(RM_BurnKernel.NearestToCentroid(new List<int>(), new List<int>(), 0, 0) == -1, "NearestToCentroid of no fire");
                    var live = new List<int> { 1, 2, 3 }; var was = new HashSet<int> { 2, 3, 9 };
                    var kept = RM_BurnKernel.CarriedStillBurning(was, live);
                    Check(kept.Count == 2 && kept.Contains(2) && kept.Contains(3), "CarriedStillBurning keeps a dead fire or drops a live one");
                }
                int mn = r.Next(1, 13), mx = r.Next(1, 13);
                RM_BurnKernel.RitePartyRange(mn, mx, out int lo, out int hi);
                Check(lo == mn && hi >= lo && (mx >= mn ? hi == mx : hi == mn), "rite party range");
                Check(RM_BurnKernel.RiteHarvestTicks(0f, 2500f) == 1 && RM_BurnKernel.RiteHarvestTicks(8f, 2500f) == 20000, "rite harvest ticks");
                Check(RM_BurnKernel.RiteRetryAtOrigin(0, false) && !RM_BurnKernel.RiteRetryAtOrigin(0, true) && !RM_BurnKernel.RiteRetryAtOrigin(3, false), "rite retry at the origin");
                // lawful cell: truth table
                for (int m = 0; m < 64; m++)
                {
                    bool inb = (m & 1) != 0, fog = (m & 2) != 0, roof = (m & 4) != 0, home = (m & 8) != 0, far = (m & 16) != 0, can = (m & 32) != 0;
                    bool want = inb && !fog && !roof && can && !home && far;
                    Check(RM_BurnKernel.LawfulBurnCell(inb, fog, roof, can ? 0.5f : 0f, home, far) == want, "LawfulBurnCell table " + m);
                }
                Check(RM_BurnKernel.TooCloseToColony(31, 32f) && !RM_BurnKernel.TooCloseToColony(32 * 32, 32f) && RM_BurnKernel.TooCloseToColony(32 * 32 - 1, 32f), "TooCloseToColony boundary");
                Steps += width + 8;
            }));
            // arson liveness over the whole slider range: persistent player fire reaches the threshold for EVERY value the UI offers
            try
            {
                Cases++;
                float cap = T.F("ArsonDebtCap"), per = T.F("ArsonDebtPerPlayerFirePerCheck"), dec = T.F("ArsonDebtDecayPerCheck");
                for (float thr = 100f; thr <= 2000f; thr += 25f)
                {
                    float d = 0f; int checks = 0;
                    while (!RM_BurnKernel.RaidCanFire(true, true, true, d, thr, cap, true, true, true) && checks < 100000) { d = RM_BurnKernel.ArsonStep(d, 1, per, cap, dec); checks++; }
                    Check(RM_BurnKernel.RaidCanFire(true, true, true, d, thr, cap, true, true, true), $"one player fire never reaches a raid threshold of {thr} (debt cap {cap})");
                    Check(checks <= cap / per + 2, $"threshold {thr} took {checks} checks");
                    Steps += checks;
                }
                // a fire that is lit and put out at once decays faster than it accrues only if decay >= per; report the relation as a metric
                ArsonNetPerFire = per - dec;
            }
            catch (Exception e) { fails.Add("burn-liveness: " + e.Message); }
            return fails;
        }

        public static long LegacyCellsLost, LegacyWidths;
        public static double ArsonNetPerFire;

        // ════════════════════════ furnace ════════════════════════
        public static long ChargeUps, ChargeDowns, ChargeHolds, RestsRolled, RestsShort, BedZeroCells;
        public static double ChargeDaysAt40, ChargeDaysAt60;
        // bar pyre_smoke_weather_chokes: cases read, the worst |gain - formula|, the outdoor tick of 'choking', the roofed pawn's worst severity
        public static long SmokeCases, SmokeChoking, SmokeClear; public static double SmokeWorstErr, SmokeRoofWorst; public static int SmokeChokingAt = -1;

        private static float StepOf(float ambient, bool nearFire)
        {
            return RM_FurnaceKernel.ChargeStep(ambient, nearFire, T.F("FurnaceChargeAmbientC"), T.F("FurnaceChargeAmbientSpanC"), T.F("FurnaceChargePerCheckAtFullHeat"),
                T.F("FurnaceBleedAmbientC"), T.F("FurnaceBleedAmbientSpanC"), T.F("FurnaceBleedPerCheckAtFullCold"), T.F("FurnaceChargePerCheckNearFire"));
        }

        private static List<string> Furnace(int n, int seed)
        {
            var fails = new List<string>();
            fails.AddRange(RunSeeded("furnace-charge", n, seed, r =>
            {
                double cA = T.F("FurnaceChargeAmbientC"), cS = T.F("FurnaceChargeAmbientSpanC"), cP = T.F("FurnaceChargePerCheckAtFullHeat");
                double bA = T.F("FurnaceBleedAmbientC"), bS = T.F("FurnaceBleedAmbientSpanC"), bP = T.F("FurnaceBleedPerCheckAtFullCold"), nf = T.F("FurnaceChargePerCheckNearFire");
                float seekBelow = T.F("FurnaceChargeSeekBelow"), avoid = T.F("FurnaceChargeAvoidAbove");
                float charge = (float)r.NextDouble();
                for (int i = 0; i < 400; i++)
                {
                    float amb = (float)(r.NextDouble() * 200.0 - 80.0);
                    bool fire = r.Next(5) == 0;
                    float step = StepOf(amb, fire);
                    double spec = amb >= cA ? cP * Math.Min(amb - cA, cS) / cS : amb <= bA ? -bP * Math.Min(bA - amb, bS) / bS : 0.0;
                    if (fire) spec += nf;
                    Check(Math.Abs(step - spec) < 1e-6, $"charge step {step}, spec {spec} at {amb:F1} C (fire {fire})");
                    Check(step >= -bP - 1e-9 && step <= cP + nf + 1e-9, "charge step outside its bounds");
                    if (!fire) { if (step > 0) ChargeUps++; else if (step < 0) ChargeDowns++; else ChargeHolds++; }
                    // monotone in ambient
                    float a2 = amb + (float)r.NextDouble() * 30f;
                    Check(StepOf(a2, fire) >= step - 1e-9f, "a warmer ambient charged less");
                    Check(fire || Math.Abs(StepOf(amb, true) - (step + nf)) < 1e-6, "near-fire is not a fixed additive step");
                    charge = RM_FurnaceKernel.ClampCharge(charge + step);
                    Check(charge >= 0f && charge <= 1f, "charge left [0,1]");
                    Check(RM_FurnaceKernel.WantsHeat(charge, seekBelow) == (charge < seekBelow) && RM_FurnaceKernel.IsFullyCharged(charge, avoid) == (charge >= avoid), "hysteresis flags");
                    Check(!(RM_FurnaceKernel.WantsHeat(charge, seekBelow) && RM_FurnaceKernel.IsFullyCharged(charge, avoid)), "a beast both wants heat and is full");
                    Steps++;
                }
                Check(StepOf((float)(bA + cA) / 2f, false) == 0f, "the dead band moved the charge");
                // time to fill from empty, at 40 and 60 C (days), as a metric
                ChargeDaysAt40 = TimeToFull(40f, avoid); ChargeDaysAt60 = TimeToFull(60f, avoid);
            }));
            fails.AddRange(RunSeeded("furnace-bed", n, seed, 14000, r =>
            {
                int minRest = T.I("FurnaceMinRestTicks");
                int resting = 0, specRest = 0, runLeft = 0; bool awakeState = true;
                for (int i = 0; i < 300; i++)
                {
                    if (runLeft <= 0) { awakeState = !awakeState; runLeft = awakeState ? 1 + r.Next(5) : 5 + r.Next(60); }
                    runLeft--;
                    bool awake = awakeState; int delta = 30 + r.Next(300);
                    var o = RM_FurnaceKernel.RestStep(ref resting, awake, delta, minRest);
                    RM_RestOutcome spec;
                    if (!awake) { specRest += delta; spec = RM_RestOutcome.Resting; }
                    else if (specRest <= 0) spec = RM_RestOutcome.NothingToReport;
                    else { spec = specRest < minRest ? RM_RestOutcome.WokeTooShort : RM_RestOutcome.WokeRested; specRest = 0; }
                    Check(o == spec, $"RestStep {o}, spec {spec}");
                    Check(resting == specRest, "rest clock drifted");
                    if (o == RM_RestOutcome.WokeRested) RestsRolled++; else if (o == RM_RestOutcome.WokeTooShort) RestsShort++;
                    Check(awake ? resting == 0 : resting > 0, "the rest clock survived a waking");
                    Steps++;
                }
                float cls = T.F("FurnaceClassicBodySize");
                float ratio = RM_FurnaceKernel.SizeRatio(r.Next(4) == 0 ? (float?)null : (float)(r.NextDouble() * 8.0), cls);
                Check(ratio >= 0.25f, "size ratio below its floor");
                Check(RM_FurnaceKernel.SizeRatio(null, cls) == 1f && RM_FurnaceKernel.SizeRatio(cls, cls) == 1f, "a classic-size beast is ratio 1");
                RM_FurnaceKernel.BedCells(ratio, T.I("FurnaceBedIgnitionMinCells"), T.I("FurnaceBedIgnitionMaxCells"), out int lo, out int hi, out float spread);
                Check(lo >= 0 && lo <= hi && spread >= 1.5f, $"bed cells {lo}..{hi}, spread {spread}");
                if (hi == 0) BedZeroCells++;
                RM_FurnaceKernel.BedCells(1f, T.I("FurnaceBedIgnitionMinCells"), T.I("FurnaceBedIgnitionMaxCells"), out int l1, out int h1, out float s1);
                Check(l1 == T.I("FurnaceBedIgnitionMinCells") && h1 == T.I("FurnaceBedIgnitionMaxCells") && s1 == 1.5f, "a ratio-1 beast must smoulder the stated cell range");
                int cd = T.I("FireHawkCooldownTicks"), last = r.Next(-100000, 100000), now = last + r.Next(0, 40000);
                Check(RM_FurnaceKernel.SortieReady(now, last, cd) == (now - last >= cd), "SortieReady");
                Check(RM_FurnaceKernel.SortieReady(last + cd, last, cd) && !RM_FurnaceKernel.SortieReady(last + cd - 1, last, cd), "SortieReady boundary");
                // the warmth maths (existing selftest covers fixed points; this is the property form)
                float rad = 0.5f + (float)r.NextDouble() * 8f, maxC = 14f, strength = (float)r.NextDouble() * 2f;
                float prev = float.MaxValue;
                for (int k = 0; k <= 20; k++)
                {
                    float d = rad * k / 20f; float off = FurnaceWarmthMath.Offset(d * d, rad, maxC, strength);
                    Check(off >= 0f && off <= maxC * strength + 1e-4f && off <= prev + 1e-5f, "warmth offset not bounded / not falling with distance");
                    prev = off;
                }
                Check(FurnaceWarmthMath.Offset(rad * rad, rad, maxC, strength) == 0f && FurnaceWarmthMath.Combine(1f, 2f) == 2f && FurnaceWarmthMath.Combine(2f, 1f) == 2f, "warmth edge / combine");
                float c0 = (float)r.NextDouble() * 3f - 1f;
                float rr = FurnaceWarmthMath.Radius(5f, 0.3f, true, c0);
                Check(rr >= 5f * 0.3f - 1e-5f && rr <= 5f + 1e-5f && FurnaceWarmthMath.Radius(5f, 0.3f, false, c0) == 5f, "warmth radius bounds");
                // owner card 2026-11-08 01:01: the room ceiling follows the weather and never falls under the floor
                float fl = T.F("FurnaceRoomFloorC"), above = T.F("FurnaceRoomAboveOutdoorC"), outd = (float)(r.NextDouble() * 140.0 - 60.0);
                float ceil = FurnaceWarmthMath.RoomHeatCeiling(fl, outd, above);
                Check(ceil >= fl && ceil >= outd + above - 1e-4f && (ceil == fl || ceil == outd + above), $"room ceiling {ceil} at outdoor {outd}");
                Check(FurnaceWarmthMath.RoomHeatCeiling(fl, outd + 1f, above) >= ceil, "a hotter day lowered the room ceiling");
                // ... and asleep in grass, the roll is due only asleep, past the grace, on a plant that can burn
                int grace = T.I("FurnaceSleepIgnitionGraceTicks"), slept = r.Next(0, 3 * grace);
                bool aw = r.Next(2) == 0, plant = r.Next(2) == 0;
                Check(RM_FurnaceKernel.SleepIgnitionDue(aw, slept, plant, grace) == (!aw && plant && slept >= grace), "SleepIgnitionDue");
                Check(!RM_FurnaceKernel.SleepIgnitionDue(false, int.MaxValue, false, grace), "a bare floor rolled for fire");
            }));
            return fails;
        }

        private static double TimeToFull(float ambient, float avoid)
        {
            float c = 0f; long ticks = 0;
            while (c < avoid && ticks < 200000000L) { c = RM_FurnaceKernel.ClampCharge(c + StepOf(ambient, false)); ticks += T.I("FurnaceChargeIntervalTicks"); if (StepOf(ambient, false) <= 0f) return -1; }
            return ticks / 60000.0;
        }

        // ════════════════════════ eco ════════════════════════
        public static long ScoresInBand, ScoresOutside, ScoresOff, AshSkips, AshAttemptsTotal, OnceHits, OnceClears, MixedSupplied;

        private static List<string> Eco(int n, int seed)
        {
            return RunSeeded("eco", n, seed, r =>
            {
                float tMin = 25f, tMax = 60f, rMin = 550f, rMax = 1000f, eMin = 0f, eMax = 2200f, bs = 30f, dw = 2.6f, div = 120f;
                float temp = (float)(r.NextDouble() * 90.0 - 10.0), rain = (float)(r.NextDouble() * 1600.0), elev = (float)(r.NextDouble() * 3000.0);
                bool gen = r.Next(10) != 0, has = r.Next(20) != 0, water = r.Next(8) == 0, mount = r.Next(6) == 0;
                float s = RM_FireEcoKernel.BiomeScore(gen, has, water, temp, rain, elev, mount, tMin, tMax, rMin, rMax, eMin, eMax, bs, dw, div);
                float spec = !gen || !has || water ? -100f
                    : temp < tMin || temp > tMax || rain < rMin || rain >= rMax || elev < eMin || elev > eMax || mount ? 0f
                    : bs + (temp - tMin) * dw + (rain - rMin) / div;
                Check(s == spec, $"biome score {s}, spec {spec}");
                if (s > 0f) { ScoresInBand++; Check(s >= bs, "an in-band score below the base score"); } else if (s == 0f) ScoresOutside++; else ScoresOff++;
                Check(RM_FireEcoKernel.BiomeScore(true, true, false, 40f, rMax, 100f, false, tMin, tMax, rMin, rMax, eMin, eMax, bs, dw, div) == 0f, "rainfall is not half-open at the top");
                Check(RM_FireEcoKernel.BiomeScore(true, true, false, 40f, rMin, 100f, false, tMin, tMax, rMin, rMax, eMin, eMax, bs, dw, div) > 0f, "rainfall floor is not inclusive");
                Check(RM_FireEcoKernel.BiomeScore(true, true, false, 40f, 700f, 100f, false, tMin, tMax, rMin, rMax, eMin, eMax, bs, dw, 0f) > 0f, "a zero rainfall divisor broke the score");
                // monotone in temperature and rainfall inside the band
                float t2 = Math.Min(tMax, 30f + (float)r.NextDouble() * 30f), r2 = 600f + (float)r.NextDouble() * 350f;
                float a1 = RM_FireEcoKernel.BiomeScore(true, true, false, t2, r2, 100f, false, tMin, tMax, rMin, rMax, eMin, eMax, bs, dw, div);
                float a2 = RM_FireEcoKernel.BiomeScore(true, true, false, Math.Min(tMax, t2 + 1f), r2 + 10f, 100f, false, tMin, tMax, rMin, rMax, eMin, eMax, bs, dw, div);
                Check(a2 >= a1, "a warmer, wetter tile scored lower");
                // the vanilla rival (arid shrubland) at the same tile: report where the Pyrelands out-bids it
                // ash on sand: the ash weathers' sand rate
                bool ashMapR = r.Next(2) == 0, accOn = r.Next(4) != 0;
                float weatherRate = r.Next(0, 5) * 0.3f, mult = r.Next(0, 13) / 4f;
                float rate = RM_FireEcoKernel.AshWeatherSandRate(weatherRate, ashMapR, accOn, mult);
                float specRate = ashMapR && accOn && weatherRate > 0f && mult > 0f ? weatherRate * mult : 0f;
                Check(rate == specRate, $"ash weather sand rate {rate}, spec {specRate}");
                if (rate <= 0f) AshSkips++; else AshAttemptsTotal++;
                // once-per-fire roll set
                var set = new HashSet<int>(); int bound = 50;
                for (int k = 0; k < 400; k++)
                {
                    int id = r.Next(120); int before = set.Count;
                    bool first = RM_FireEcoKernel.MarkOnce(set, id, bound);
                    Check(set.Count <= bound + 1, "the rolled set outgrew its bound");
                    if (before > bound) { OnceClears++; Check(first && set.Count == 1, "the set was not cleared wholesale past its bound"); } else OnceHits += first ? 1 : 0;
                    Check(set.Contains(id), "MarkOnce did not record the id");
                    Check(!RM_FireEcoKernel.MarkOnce(set, id, bound + 1000), "MarkOnce returned true twice for one id");
                    Steps++;
                }
                // a reload re-issues the same fire ids (PYRE_SCORCHFRUIT_DIAGNOSE_FIRE_BEARS_NOTHING): the roll set is per owner (Map), so
                // the reloaded map's fires each take their one roll again; the old owner still refuses a second roll; the regression
                // model (one rlShared set, the pre-fix static) blocks every reloaded fire
                {
                    var rlTables = new System.Runtime.CompilerServices.ConditionalWeakTable<object, HashSet<int>>();
                    object rlOld = new object(), rlNew = new object();
                    var rlShared = new HashSet<int>();
                    int rlIds = 1 + r.Next(60), rlFirst = 1000 + r.Next(5000), reRolled = 0, rlSharedRolled = 0;
                    for (int k = 0; k < rlIds; k++)
                    {
                        Check(RM_FireEcoKernel.TakeFruitRoll(RM_FireEcoKernel.RollSetFor(rlTables, rlOld), rlFirst + k, 100000, (a, b) => true) == 0,
                            "a first-session fire did not take its roll");
                        RM_FireEcoKernel.TakeFruitRoll(rlShared, rlFirst + k, 100000, (a, b) => true);
                    }
                    for (int k = 0; k < rlIds; k++)
                    {
                        if (RM_FireEcoKernel.TakeFruitRoll(RM_FireEcoKernel.RollSetFor(rlTables, rlNew), rlFirst + k, 100000, (a, b) => true) >= 0) reRolled++;
                        if (RM_FireEcoKernel.TakeFruitRoll(rlShared, rlFirst + k, 100000, (a, b) => true) >= 0) rlSharedRolled++;
                        Check(RM_FireEcoKernel.TakeFruitRoll(RM_FireEcoKernel.RollSetFor(rlTables, rlOld), rlFirst + k, 100000, (a, b) => true) == -1,
                            "the first session's fire took a second roll");
                    }
                    Check(reRolled == rlIds, $"after a reload only {reRolled} of {rlIds} re-issued fire ids took their roll");
                    Check(rlSharedRolled == 0, $"the regression model is blind: a shared set let {rlSharedRolled} re-issued ids roll");
                    Check(ReferenceEquals(RM_FireEcoKernel.RollSetFor(rlTables, rlNew), RM_FireEcoKernel.RollSetFor(rlTables, rlNew)), "one owner got two sets");
                }
                // the wild-plant allowlist on a mixed patch (ALLOWLIST_DIAGNOSE_BARE_MIXED_PATCHES): a foreign open cell ends on allowlisted
                // plants only and is empty only when no grass can grow; native and cave cells are never supplied; the regression model
                // (strip only) leaves the same foreign cell empty, so the check can see the bug
                {
                    var wlNative = new List<string> { "ember", "quick" };
                    var wlAllow = new HashSet<string>(wlNative);
                    var wlGrow = new HashSet<string>();
                    foreach (string g in wlNative) if (r.Next(4) != 0) wlGrow.Add(g);
                    var wlCand = new List<string>();
                    int wlForeign = r.Next(6);
                    for (int k = 0; k < wlForeign; k++) wlCand.Add("foreign" + k);
                    bool wlHasNative = r.Next(3) == 0;   // a native cell's vanilla list
                    if (wlHasNative) wlCand.Add("ember");
                    var wlStrip = new List<string>(wlCand);
                    RM_FireEcoKernel.ApplyWildAllowlist(wlStrip, wlNative, d => wlAllow.Contains(d), d => wlGrow.Contains(d), false);
                    Check(wlStrip.Count == (wlHasNative ? 1 : 0), $"a native or cave cell changed beyond the strip: {string.Join(",", wlStrip)}");
                    var wlMixed = new List<string>(wlCand);
                    RM_FireEcoKernel.ApplyWildAllowlist(wlMixed, wlNative, d => wlAllow.Contains(d), d => wlGrow.Contains(d), true);
                    Check(wlMixed.TrueForAll(d => wlAllow.Contains(d)), $"a foreign plant survived on a mixed cell: {string.Join(",", wlMixed)}");
                    Check(wlMixed.Count == new HashSet<string>(wlMixed).Count, $"a supplied grass is listed twice: {string.Join(",", wlMixed)}");
                    Check(wlMixed.Count > 0 || wlGrow.Count == 0, "a mixed cell where a grass can grow ended with an empty list");
                    foreach (string g in wlNative) Check(wlMixed.Contains(g) == (wlGrow.Contains(g) || (wlHasNative && g == "ember")), $"grass {g} wrongly supplied or missing");
                    if (!wlHasNative && wlGrow.Count > 0) { MixedSupplied++; Check(wlStrip.Count == 0, "the regression model is blind: strip-only kept a plant"); }
                }
                // the ullai follow the two-day-old burn (PYRE_HERD_DRIVE_BUILD_TWO_DAYS_LATER), decomposed: (1) the decision table once the
                // chance roll passes, against its spec; (2) the compressed drive - burn A recorded, the history backdated by the lag, burn B
                // recorded fresh - makes HistoryIndexAgo(lag) answer A, never B, and the herd far from A walks to A
                {
                    bool fb_av = r.Next(4) != 0, fb_ash = r.Next(2) == 0;
                    float fb_settle = 6f, fb_rad = 10f, fb_dist = (float)(r.NextDouble() * 40.0);
                    var fb_act = RM_BurnKernel.FollowBurnDecision(fb_av, fb_ash, fb_dist, fb_settle, fb_rad);
                    var fb_spec = fb_av ? (fb_ash && fb_dist <= fb_settle + fb_rad ? RM_FollowBurnAction.Stay : RM_FollowBurnAction.GoAnchor)
                                  : (fb_ash ? RM_FollowBurnAction.Stay : RM_FollowBurnAction.GoNearestAsh);
                    Check(fb_act == fb_spec, $"follow-burn decision {fb_act}, spec {fb_spec} (anchor {fb_av}, ash {fb_ash}, dist {fb_dist})");
                    Check(RM_BurnKernel.FollowBurnDecision(true, true, fb_settle + fb_rad, fb_settle, fb_rad) == RM_FollowBurnAction.Stay, "the settle edge is not inclusive");
                    Check(RM_BurnKernel.FollowBurnDecision(true, false, 0f, fb_settle, fb_rad) == RM_FollowBurnAction.GoAnchor, "off-ash at the anchor stayed");

                    int fb_lag = 120000, fb_interval = 2500, fb_keep = 600000, fb_now = 300000 + r.Next(100000);
                    var fb_hTicks = new List<int>(); var fb_hCells = new List<int>();   // cell 1 = burn A, 2 = burn B
                    int fb_aSamples = 1 + r.Next(4);
                    for (int k = 0; k < fb_aSamples; k++) RM_BurnKernel.RecordHistory(fb_hTicks, fb_hCells, fb_now + k * fb_interval, 1, fb_interval, fb_keep);
                    fb_now += fb_aSamples * fb_interval;
                    Check(RM_BurnKernel.BackdateHistory(fb_hTicks, fb_lag + fb_interval) == fb_aSamples, "backdate did not shift every sample");
                    int fb_bSamples = 1 + r.Next(4);
                    for (int k = 0; k < fb_bSamples; k++) RM_BurnKernel.RecordHistory(fb_hTicks, fb_hCells, fb_now + k * fb_interval, 2, fb_interval, fb_keep);
                    fb_now += (fb_bSamples - 1) * fb_interval;
                    int fb_at = RM_BurnKernel.HistoryIndexAgo(fb_hTicks, fb_now, fb_lag);
                    Check(fb_at >= 0 && fb_hCells[fb_at] == 1, $"after the backdate the {fb_lag}-tick-old anchor is burn {(fb_at >= 0 ? fb_hCells[fb_at] : -1)}, not the old burn A");
                    Check(fb_hCells[fb_hCells.Count - 1] == 2, "the fresh burn B was not recorded after the backdate");
                    // without the backdate both burns are minutes old and there is no anchor at all (no sample is lag-old): the
                    // drive's discriminating read is the backdated one, where B is also present and NOT chosen
                    float fb_herdToA = 50f + (float)(r.NextDouble() * 80.0);
                    Check(RM_BurnKernel.FollowBurnDecision(true, true, fb_herdToA, fb_settle, fb_rad) == RM_FollowBurnAction.GoAnchor, "a herd 50+ cells from the anchor stayed");
                }
                // scorch fruit over a fully grassed cohort ignited at once (SCORCH_FRUIT_FIX_ROLLS_BEFORE_THE_ASHES): every cell's grass
                // burns out at some tick, its fire dies within one complex-calc (150 ticks) after; the roll must wait for the ashes. One case in 20
                // runs the cohort (it is ~100x a gate case).
                if (r.Next(20) == 0)
                {
                    int w = 3 + r.Next(10), cells = w * w;
                    var burnOut = new int[cells]; var dies = new int[cells]; var plant = new bool[cells]; var fruit = new bool[cells];
                    // vanilla Fire: the plant dies to DoFireDamage inside a 150-tick complex calc, and the NEXT complex calc finds no fuel and
                    // destroys the fire, so a burned-out cell's fire lives through the intervals between (RimSage Fire.DoComplexCalcs)
                    for (int k = 0; k < cells; k++) { burnOut[k] = 150 * (1 + r.Next(20)) + 15 * r.Next(10); dies[k] = burnOut[k] + 150; plant[k] = true; }
                    var rolledNew = new HashSet<int>(); var rolledOld = new HashSet<int>(); int oldFruit = 0, rolls = 0;
                    for (int t = 15; t <= 3400; t += 15)
                    {
                        for (int k = 0; k < cells; k++) if (plant[k] && !fruit[k] && t >= burnOut[k]) plant[k] = false;
                        for (int k = 0; k < cells; k++)
                        {
                            if (t >= dies[k]) continue;
                            int kx = k % w, kz = k / w;
                            Func<int, int, bool> legal = (dx, dz) =>
                            {
                                int x = kx + dx, z = kz + dz;
                                return x >= 0 && z >= 0 && x < w && z < w && !plant[z * w + x];
                            };
                            // the pre-fix order: the one roll on the first interval, spot or no spot
                            if (RM_FireEcoKernel.MarkOnce(rolledOld, k, 100000) && RM_FireEcoKernel.FirstFruitSpot(legal) >= 0) oldFruit++;
                            int before = rolledNew.Count;
                            int sp = RM_FireEcoKernel.TakeFruitRoll(rolledNew, k, 100000, legal);
                            if (sp < 0) { Check(rolledNew.Count == before, "a fire was marked without taking its roll"); continue; }
                            rolls++;
                            Check(rolledNew.Count == before + 1, "a roll did not mark its fire");
                            int sx = kx + RM_FireEcoKernel.FruitSpotDx[sp], sz = kz + RM_FireEcoKernel.FruitSpotDz[sp];
                            Check(sx >= 0 && sz >= 0 && sx < w && sz < w && !plant[sz * w + sx], "fruit spot is off-map or still holds a plant");
                            plant[sz * w + sx] = true; fruit[sz * w + sx] = true; // chance 1: every roll fruits
                            Check(RM_FireEcoKernel.TakeFruitRoll(rolledNew, k, 100000, (a, b) => true) == -1, "a fire took a second roll");
                        }
                    }
                    // a fire that never rolled had no bare cell all its life: its own cell burned out under it, so another fire's fruit took it
                    for (int k = 0; k < cells; k++) Check(rolledNew.Contains(k) || fruit[k], $"fire {k} of {cells} died without its roll and its burned cell bears no fruit");
                    Check(rolls > 0, "no fire in a burned cohort took its roll");
                    Check(oldFruit == 0, $"the first-interval roll found {oldFruit} spots in a fully grassed cohort - the regression model is blind");
                    {   // FLOWWORKS_IRRIGATION_PER_CELL_FLUID: acceptance is per CELL, so a tar canal on a water map waters nothing
                        var fresh = new HashSet<string> { "RM_Fluid_Water" };
                        var pal = new List<string> { "RM_Fluid_Water", "RM_Fluid_Tar", null, "RM_Fluid_Oil" };
                        bool defOk = RimMandrake.Shared.FlowWorksIrrigationKernel.DefaultAccepted("RM_Fluid_Water", fresh);
                        bool[] keys = RimMandrake.Shared.FlowWorksIrrigationKernel.AcceptedKeys(pal, fresh, defOk);
                        Check(defOk && keys.Length == 4 && keys[0] && !keys[1] && keys[2] && !keys[3], "AcceptedKeys: water yes, tar/oil no, a null entry takes the default");
                        Check(RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 1, keys, defOk) && !RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 2, keys, defOk)
                              && !RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 4, keys, defOk), "a tar or oil canal cell waters as water");
                        Check(RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 0, keys, defOk) && RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 3, keys, defOk)
                              && RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 9, keys, defOk), "an unrecorded / null / past-palette key does not take the map default");
                        Check(!RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(0, 1, 1, keys, defOk) && !RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 0, 1, keys, defOk),
                              "an undug or dry cell irrigates");
                        bool tarMapDef = RimMandrake.Shared.FlowWorksIrrigationKernel.DefaultAccepted("RM_Fluid_Tar", fresh);
                        bool[] tarKeys = RimMandrake.Shared.FlowWorksIrrigationKernel.AcceptedKeys(pal, fresh, tarMapDef);
                        Check(!tarMapDef && RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 1, tarKeys, tarMapDef) && !RimMandrake.Shared.FlowWorksIrrigationKernel.IsSource(2, 1, 0, tarKeys, tarMapDef),
                              "on a tar-default map a recorded water cell must water and an unrecorded cell must not");
                        Check(RimMandrake.Shared.FlowWorksIrrigationKernel.DefaultAccepted(null, null) && !RimMandrake.Shared.FlowWorksIrrigationKernel.DefaultAccepted(null, fresh)
                              && RimMandrake.Shared.FlowWorksIrrigationKernel.AcceptedKeys(pal, null, true)[1], "a null accepted set accepts any liquid");
                        Check(RimMandrake.Shared.FlowWorksIrrigationKernel.NothingAccepted(new[] { false, false }, false) && !RimMandrake.Shared.FlowWorksIrrigationKernel.NothingAccepted(new[] { false, true }, false)
                              && !RimMandrake.Shared.FlowWorksIrrigationKernel.NothingAccepted(null, true), "NothingAccepted");
                    }
                    // ASH_FIELD_FIX_FORGETS_THE_WATER: the Black Rain setting at 0 dries the field at once; wet-to-dry is an overlay edge.
                    Check(RM_FireEcoKernel.BlackRainWaters(5000, 4000, 24f, false) && !RM_FireEcoKernel.BlackRainWaters(5000, 4000, 0f, false)
                          && !RM_FireEcoKernel.BlackRainWaters(5000, 4000, 24f, true) && !RM_FireEcoKernel.BlackRainWaters(4000, 4000, 24f, false), "BlackRainWaters table");
                    {   // RIMMANDRAKE_TUNE_BLACK_RAIN_DOUSING_VANILLA_RAIN_TOO_WEAK: the live rain_fire.py pads, modelled on vanilla's 150-tick beat.
                        // An ember-grass fire (Flammability 1.6) lit at 1.2: vanilla rain alone never puts it out; black rain at the
                        // shipped dousing does within 1,250 ticks (the live bar: >= 1,000 ticks before a clear pad's 2,250).
                        float van = 1.2f, blk = 1.2f; int blkOut = -1;
                        for (int beat = 1; beat <= 40; beat++)
                        {
                            van = RM_FireEcoKernel.FireSizeAfterRainBeat(van, 1.6f, 1f, 0f);
                            blk = RM_FireEcoKernel.FireSizeAfterRainBeat(blk, 1.6f, 1f, RM_FireEcoKernel.BlackRainDouseAmount(true, true, RM_FireEcoKernel.BlackRainDousingDefault, 1f, true));
                            if (blk <= 0f && blkOut < 0) blkOut = beat * 150;
                        }
                        Check(van > 0f, "vanilla rain alone put out an ember-grass fire (the model no longer matches the measured visit)");
                        Check(blkOut > 0 && blkOut <= 1250, "black rain at the shipped dousing does not put an ember-grass fire out within 1,250 ticks: " + blkOut);
                        float sh = (float)r.NextDouble(), d = (float)(r.NextDouble() * 100.0);
                        Check(RM_FireEcoKernel.BlackRainDouseAmount(true, true, d, sh, false) == 0f
                              && RM_FireEcoKernel.BlackRainDouseAmount(false, true, d, sh, true) == 0f
                              && RM_FireEcoKernel.BlackRainDouseAmount(true, false, d, sh, true) == 0f
                              && RM_FireEcoKernel.BlackRainDouseAmount(true, true, d, 0f, true) == 0f, "black rain douses a sheltered, switched-off or clear-sky fire");
                        Check(Math.Abs(RM_FireEcoKernel.BlackRainDouseAmount(true, true, d, sh, true) - d * sh) < 1e-4f, "dousing is not the setting times the sky's share");
                        Check(Math.Abs(RM_FireEcoKernel.BlackRainShare(true, false, sh) - sh) < 1e-6f && Math.Abs(RM_FireEcoKernel.BlackRainShare(false, true, sh) - (1f - sh)) < 1e-6f
                              && RM_FireEcoKernel.BlackRainShare(true, true, sh) == 1f && RM_FireEcoKernel.BlackRainShare(false, false, sh) == 0f, "BlackRainShare blend");
                        Check(RM_FireEcoKernel.FireExposedToRain(false, false, false) && !RM_FireEcoKernel.FireExposedToRain(true, true, true)
                              && !RM_FireEcoKernel.FireExposedToRain(true, false, false) && RM_FireEcoKernel.FireExposedToRain(true, false, true), "FireExposedToRain is vanilla's VulnerableToRain");
                    }
                    {   // bar pyre_smoke_weather_chokes: the smoke chokes only a breathing pawn under open sky, scaled by the sky's share and
                        // (1 - resistance); never under a roof, never switched off. The table weight is the XML weight x frequency, 0 off.
                        bool g = r.Next(2) == 0, on = r.Next(2) == 0;
                        for (int k = 0; k < 25; k++)  // 25 pawns a draw: the draw's own switches on even pawns, both open on odd ones
                        {
                        float sh = (float)r.NextDouble() * 1.4f - 0.2f, res = (float)r.NextDouble() * 1.4f - 0.2f;
                        bool br = r.Next(2) == 0, roof = r.Next(2) == 0;
                        bool kg = k % 2 == 0 ? g : true, kon = k % 2 == 0 ? on : true;
                        float gain = RM_FireEcoKernel.SmokeSeverityGain(kg, kon, sh, br, roof, res);
                        float shc = sh < 0f ? 0f : (sh > 1f ? 1f : sh), rc = res < 0f ? 0f : (res > 1f ? 1f : res);
                        float want = (kg && kon && br && !roof && sh > 0f) ? RM_FireEcoKernel.SmokeGainPerCheck * shc * (1f - rc) : 0f;
                        SmokeCases++; if (gain > 0f) SmokeChoking++; else SmokeClear++;
                        SmokeWorstErr = Math.Max(SmokeWorstErr, Math.Abs(gain - want));
                        Check(Math.Abs(gain - want) < 1e-6f, $"SmokeSeverityGain({kg},{kon},{sh},{br},{roof},{res}) = {gain}, want {want}");
                        Check(gain >= 0f && gain <= RM_FireEcoKernel.SmokeGainPerCheck, "SmokeSeverityGain outside 0..SmokeGainPerCheck: " + gain);
                        }
                        Check(RM_FireEcoKernel.SmokeSeverityGain(true, true, 1f, true, true, 0f) == 0f, "the smoke choked a pawn under a roof");
                        Check(RM_FireEcoKernel.SmokeSeverityGain(true, true, 1f, true, false, 0f) == RM_FireEcoKernel.SmokeGainPerCheck, "a full smoke sky did not choke an outdoor pawn by the full beat");
                        // The sign's clock: a full sky, no resistance, beats of SmokeCheckIntervalTicks against the def's recovery. The
                        // outdoor pawn must read "choking" (0.35) inside 4 game hours (10,000 ticks, the smoke's shortest duration) and the
                        // roofed one must read 0 throughout.
                        float outSev = 0f, inSev = 0f; int chokingAt = -1;
                        float recPerBeat = RM_FireEcoKernel.SmokeRecoveryPerDay * RM_FireEcoKernel.SmokeCheckIntervalTicks / 60000f;
                        for (int t = RM_FireEcoKernel.SmokeCheckIntervalTicks; t <= 10000; t += RM_FireEcoKernel.SmokeCheckIntervalTicks)
                        {
                            outSev = Math.Max(0f, Math.Min(1f, outSev + RM_FireEcoKernel.SmokeSeverityGain(true, true, 1f, true, false, 0f) - recPerBeat));
                            inSev = Math.Max(0f, Math.Min(1f, inSev + RM_FireEcoKernel.SmokeSeverityGain(true, true, 1f, true, true, 0f) - recPerBeat));
                            if (outSev >= 0.35f && chokingAt < 0) chokingAt = t;
                        }
                        Check(chokingAt > 0 && chokingAt <= 10000, "an outdoor pawn under full smoke does not reach 'choking' (0.35) within 10,000 ticks: " + chokingAt);
                        Check(inSev == 0f, "a roofed pawn's smoke severity rose: " + inSev);
                        SmokeChokingAt = chokingAt; SmokeRoofWorst = Math.Max(SmokeRoofWorst, inSev);
                        float xw = (float)r.NextDouble() * 10f, fq = (float)r.NextDouble() * 4f - 0.5f;
                        float tw = RM_FireEcoKernel.SmokeTableWeight(xw, on, g, fq);
                        Check(Math.Abs(tw - ((on && g && xw > 0f && fq > 0f) ? xw * fq : 0f)) < 1e-5f, $"SmokeTableWeight({xw},{on},{g},{fq}) = {tw}");
                        Check(RM_FireEcoKernel.SmokeTableWeight(RM_FireEcoKernel.SmokeTableWeightDefault, true, true, 1f) == RM_FireEcoKernel.SmokeTableWeightDefault,
                              "the shipped settings do not give the shipped table weight");
                    }
                    Check(RM_FireEcoKernel.WateredExpiredWithin(3900, 4000, 250) && RM_FireEcoKernel.WateredExpiredWithin(4000, 4000, 250)
                          && !RM_FireEcoKernel.WateredExpiredWithin(3750, 4000, 250) && !RM_FireEcoKernel.WateredExpiredWithin(4001, 4000, 250)
                          && !RM_FireEcoKernel.WateredExpiredWithin(0, 100, 250) && !RM_FireEcoKernel.WateredExpiredWithin(-1, 100, 250), "WateredExpiredWithin boundaries");
                    {   // PyrelandsWetRoots growth season (map w 2026-11-08): wet roots open the season on the hot side only, never shut it
                        float mn = (float)(r.NextDouble() * 20.0) - 5f, mx = mn + 10f + (float)(r.NextDouble() * 50.0);
                        float t = mn - 20f + (float)(r.NextDouble() * (mx - mn + 60f)), cool = (float)(r.NextDouble() * 30.0) - 5f;
                        bool van = t > mn && t < mx, wet = RM_FireEcoKernel.WetRootGrowthSeason(t, mn, mx, cool);
                        float roots = RM_FireEcoKernel.WetRootTemperature(t, cool);
                        Check(!van || wet, "wet roots shut a growth season vanilla had open");
                        Check(t >= mx || wet == van, "wet roots moved the season below the heat stop (a cold cell counted warmer)");
                        Check(cool > 0f || wet == van, "no cooling, yet the season moved");
                        Check(van || !wet || (roots > mn && roots < mx), "wet roots opened a season the cooled roots do not stand in");
                    }
                    Check(RM_FireEcoKernel.WetRootGrowthSeason(58.8f, 0f, 58f, 15f) && RM_FireEcoKernel.WetRootGrowthSeason(58f, 0f, 58f, 15f)
                          && !RM_FireEcoKernel.WetRootGrowthSeason(58.8f, 0f, 58f, 0f) && !RM_FireEcoKernel.WetRootGrowthSeason(73f, 0f, 58f, 15f)
                          && !RM_FireEcoKernel.WetRootGrowthSeason(-2f, 0f, 58f, 15f) && RM_FireEcoKernel.WetRootGrowthSeason(30f, 0f, 58f, 15f),
                          "WetRootGrowthSeason: map w's 58.8 C rice grows wet, the 73 C stop and the cold side stay vanilla");
                    for (int m = 0; m < 16; m++)   // SCORCH_FRUIT_FIX_LANDS_ON_FIREBREAK: only bare standable Pyrelands ground takes a pod
                        Check(RM_FireEcoKernel.FruitLandingLegal((m & 1) != 0, (m & 2) != 0, (m & 4) != 0, (m & 8) != 0) == (m == 11), "FruitLandingLegal table " + m);
                    Check(RM_FireEcoKernel.IsScorchableGround(RM_FireEcoKernel.DeepAshDefName)
                          && !RM_FireEcoKernel.IsScorchableGround("WoodPlankFloor"), "a pod could land on a floor");
                    var rsKeep = RM_FireEcoKernel.RolledStillBurning(new HashSet<int> { 1, 2, 3 }, new[] { 2, 3, 4 });
                    Check(rsKeep.Count == 2 && rsKeep.Contains(2) && rsKeep.Contains(3) && RM_FireEcoKernel.RolledStillBurning(null, new[] { 1 }).Count == 0,
                          "RolledStillBurning keeps exactly the rolled fires still burning");
                    Check(RM_FireEcoKernel.FirstFruitSpot((a, b) => true) == 0 && RM_FireEcoKernel.FruitSpotDx[0] == 0 && RM_FireEcoKernel.FruitSpotDz[0] == 0, "the burned cell itself is not scanned first");
                }
                // late ruin sweep (PYRE_RUINS_DIAGNOSE_JUNKYARD_STAYS_PRISTINE): subject table and the never-lighten rung rule
                for (int m = 0; m < 16; m++)
                {
                    bool art = (m & 1) != 0, fac = (m & 2) != 0, des = (m & 4) != 0, rock = (m & 8) != 0;
                    Check(RM_FireEcoKernel.IsScorchableRuin(art, fac, des, rock) == (art && !fac && des && !rock), "IsScorchableRuin table " + m);
                }
                {
                    // one-step ruin sweep (PYRE_ASH_BUILD_EVERY_SCAR_A_SEEDBED): deep ash on every non-water cell not already deep ash
                    string[] terr = { null, "Soil", "TileLimestone", "AncientConcrete", "RM_FE_Ground_Soil", "RM_FE_Ash_Deep" };
                    string cur = terr[r.Next(terr.Length)]; bool wet = r.Next(6) == 0;
                    Check(RM_FireEcoKernel.RuinScorchLays(wet, cur) == (!wet && cur != "RM_FE_Ash_Deep"), $"RuinScorchLays water={wet} on {cur}");
                    Check(RM_FireEcoKernel.RuinScorchLays(false, "TileLimestone") && !RM_FireEcoKernel.RuinScorchLays(false, "RM_FE_Ash_Deep") && !RM_FireEcoKernel.RuinScorchLays(true, "Soil"), "RuinScorchLays corners");
                }
                // ash field (PYRE_ASH_BUILD_EVERY_SCAR_A_SEEDBED §3-§4): fresh-burn bonus vs its spec formula, then the invariants
                {
                    float af_bonus = (float)(r.NextDouble() * 1.5);
                    int af_dur = 60000 * (1 + r.Next(20)), af_burn = r.Next(4) == 0 ? -1 : r.Next(1000000), af_now = Math.Max(0, af_burn) + r.Next(-1000, 2 * af_dur);
                    float bGot = RM_FireEcoKernel.BurnBonus(af_burn, af_now, af_bonus, af_dur);
                    double bF = af_burn < 0 || af_now < af_burn || af_bonus <= 0f ? 0 : 1 - (double)(af_now - af_burn) / af_dur;
                    double bSpec = Math.Max(0, Math.Min(1, bF)) * (af_burn < 0 || af_now < af_burn || af_bonus <= 0f ? 0 : af_bonus);
                    Check(Math.Abs(bGot - bSpec) < 1e-4, $"BurnBonus af_burn={af_burn} af_now={af_now} af_bonus={af_bonus} af_dur={af_dur}: {bGot}, bSpec {bSpec}");
                    Check(bGot >= 0f && bGot <= af_bonus + 1e-6f, "bonus outside [0, base]");
                    if (af_burn >= 0 && af_now >= af_burn)
                    {
                        // decay: later never larger; re-af_burn resets to full
                        Check(RM_FireEcoKernel.BurnBonus(af_burn, af_now + 2500, af_bonus, af_dur) <= bGot + 1e-6f, "the bonus grew with time");
                        Check(Math.Abs(RM_FireEcoKernel.BurnBonus(af_now, af_now, af_bonus, af_dur) - af_bonus) < 1e-6f, "a re-burn did not restart at full");
                        Check(RM_FireEcoKernel.BurnBonus(af_burn, af_burn + af_dur, af_bonus, af_dur) == 0f, "the bonus outlived its duration");
                    }
                    float af_dry = (float)r.NextDouble(), af_wat = af_dry + (float)r.NextDouble() * 1.5f, af_b = (float)r.NextDouble();
                    bool af_w = r.Next(2) == 0, af_on = r.Next(2) == 0;
                    float af_fert = RM_FireEcoKernel.AshFertility(af_dry, af_wat, af_w, af_on, af_b, 2f);
                    Check(Math.Abs(af_fert - Math.Min(2f, (af_on && af_w ? af_wat : af_dry) + af_b)) < 1e-6f && af_fert <= 2f, $"AshFertility {af_fert}");
                    Check(RM_FireEcoKernel.AshFertility(0.4f, 1.4f, true, true, 0f, 2f) == 1.4f && RM_FireEcoKernel.AshFertility(0.4f, 1.4f, true, false, 0f, 2f) == 0.4f && RM_FireEcoKernel.AshFertility(0.4f, 1.4f, true, true, 0.9f, 2f) == 2f, "AshFertility shipped corners (watered, water off, cap)");
                    Check(RM_FireEcoKernel.BurnStampMay(true, true, true, false, true) && !RM_FireEcoKernel.BurnStampMay(true, false, true, false, true) && !RM_FireEcoKernel.BurnStampMay(true, true, true, true, true) && !RM_FireEcoKernel.BurnStampMay(false, true, true, false, true) && !RM_FireEcoKernel.BurnStampMay(true, true, true, false, false), "BurnStampMay table");
                    Check(RM_FireEcoKernel.ExtendWatered(500, 100, 200) == 500 && RM_FireEcoKernel.ExtendWatered(100, 100, 200) == 300, "ExtendWatered keeps the later stamp");
                    RM_FireEcoKernel.SplitClear(40f, true, 1f, out float af_ad, out float af_cl);
                    RM_FireEcoKernel.SplitClear(40f, false, 1f, out float af_ad0, out float af_cl0);
                    RM_FireEcoKernel.SplitClear(40f, true, 0.25f, out float af_ad1, out float af_cl1);
                    Check(af_ad == 40f && af_cl == 0f && af_ad0 == 0f && af_cl0 == 40f && af_ad1 == 10f && af_cl1 == 30f, "SplitClear (ambient ash share)");
                    Check(Math.Abs(RM_FireEcoKernel.BonusDaysLeft(0, 180000, 360000) - 3f) < 1e-6f && RM_FireEcoKernel.BonusDaysLeft(-1, 5, 360000) == 0f, "BonusDaysLeft");
                }
                // 🔴 THE REGRESSION (design §4): the fire-tick gate must admit deep ash (~85% of the biome) or ash dusting,
                // scorch-fruit and the burn stamp go silent there. It still refuses paved floors.
                Check(RM_FireEcoKernel.IsScorchableGround("RM_FE_Ash_Deep"), "the fire-tick gate refuses RM_FE_Ash_Deep: dusting, scorch-fruit and the burn stamp would stop on ~85% of the Pyrelands");
                Check(RM_FireEcoKernel.FireTickMayRoll(true, true, true, true, false, RM_FireEcoKernel.IsScorchableGround("RM_FE_Ash_Deep")), "a ground fire on deep ash does not roll");
                Check(RM_FireEcoKernel.BurnStampMay(true, true, true, false, RM_FireEcoKernel.IsScorchableGround("RM_FE_Ash_Deep")), "a ground fire on deep ash is not stamped");
                Check(!RM_FireEcoKernel.IsScorchableGround("Concrete"), "a paved floor counts as scorchable ground");
                // RIMMANDRAKE_KEEP_VANILLA_ASH_OFF_ONLY_PYRELANDS_GROUND (FlowWorks visit 14, sc_canal_fire): vanilla's Filth_Ash is kept
                // off only ground that already is, or lies under, the biome's own ash. Ordinary soil keeps vanilla's ash on any map.
                Check(!RM_FireEcoKernel.VanillaAshRefused(true, true, false, "Soil", 0f), "a burned square of ordinary soil with no ash on it, on a map with no sandstorm, gets no vanilla ash");
                Check(!RM_FireEcoKernel.VanillaAshRefused(true, false, false, "Soil", 0f), "ordinary soil on a sandstorm map gets no vanilla ash");
                Check(RM_FireEcoKernel.VanillaAshRefused(true, true, false, "RM_FE_Ash_Deep", 0f) && RM_FireEcoKernel.VanillaAshRefused(true, true, false, "RM_FE_Ground_Soil", 0f),
                    "Pyrelands ground takes vanilla ash on top of its own (the shipped default changed)");
                Check(RM_FireEcoKernel.VanillaAshRefused(true, true, false, "Soil", 0.2f), "ordinary soil under loose ash takes vanilla ash on top of it");
                Check(!RM_FireEcoKernel.VanillaAshRefused(true, false, false, "Sand", 0.2f), "real sand depth on a sandstorm map is read as ash");
                for (int m = 0; m < 16; m++)
                {
                    bool g = (m & 1) != 0, am = (m & 2) != 0, fl = (m & 4) != 0, dp = (m & 8) != 0;
                    foreach (string t in new[] { "Soil", "Gravel", "Concrete", "RM_FE_Ash_Deep", "RM_FE_Ground_Sand", null })
                    {
                        bool want = g && !fl && (RM_FireEcoKernel.IsPyrelandsGround(t) || (am && dp));
                        Check(RM_FireEcoKernel.VanillaAshRefused(g, am, fl, t, dp ? 0.3f : 0f) == want, $"VanillaAshRefused table {m} {t ?? "null"}");
                    }
                }
                // gates, exhaustively
                for (int m = 0; m < 64; m++)
                {
                    bool pe = (m & 1) != 0, ash = (m & 2) != 0, fruit = (m & 4) != 0, spawned = (m & 8) != 0, att2 = (m & 16) != 0, scorch = (m & 32) != 0;
                    bool want3 = pe && (ash || fruit) && spawned && !att2 && scorch;
                    Check(RM_FireEcoKernel.FireTickMayRoll(pe, ash, fruit, spawned, att2, scorch) == want3, "FireTickMayRoll table " + m);
                }
                Check(RM_FireEcoKernel.BurrowMayStart(5000, -1, 7500), "BurrowMayStart: never timed out");
                Check(!RM_FireEcoKernel.BurrowMayStart(5000, 1000, 7500) && !RM_FireEcoKernel.BurrowMayStart(8499, 1000, 7500), "BurrowMayStart: inside the cooldown refuses");
                Check(RM_FireEcoKernel.BurrowMayStart(8500, 1000, 7500), "BurrowMayStart: cooldown elapsed");
                Check(RM_FireEcoKernel.BurrowMayStart(10, 90000, 7500), "BurrowMayStart: a record from another game is expired");
                // ASHWALLOW_HEAT_DOME_WIRE_CURLS_UP_LATE: a heat hit domes only an opted-in, conscious, sane burrower with every switch on.
                for (int m = 0; m < 256; m++)
                {
                    bool h = (m & 1) != 0, o = (m & 2) != 0, mo = (m & 4) != 0, bo = (m & 8) != 0, d = (m & 16) != 0,
                         al = (m & 32) != 0, dn = (m & 64) != 0, ms = (m & 128) != 0;
                    Check(RM_FireEcoKernel.DomeOnHeatHit(h, o, mo, bo, d, al, dn, ms) == (h && o && mo && bo && d && al && !dn && !ms), "DomeOnHeatHit table " + m);
                }
                Check(RM_FireEcoKernel.BurrowHeatHoldUntil(1000, -1, 600) == 1600, "BurrowHeatHoldUntil: first hit");
                Check(RM_FireEcoKernel.BurrowHeatHoldUntil(1000, 5000, 600) == 5000, "BurrowHeatHoldUntil: a longer hold is kept");
                Check(RM_FireEcoKernel.BurrowHeatHoldUntil(1500, 1600, 600) == 2100, "BurrowHeatHoldUntil: a re-hit extends");
                Check(RM_FireEcoKernel.BurrowHeatHoldUntil(1000, -1, -5) == 1000, "BurrowHeatHoldUntil: a negative hold is zero");
                Check(RM_FireEcoKernel.BurrowMayEmerge(1000, -1, false) && !RM_FireEcoKernel.BurrowMayEmerge(1000, -1, true), "BurrowMayEmerge: never hit, fire decides");
                Check(!RM_FireEcoKernel.BurrowMayEmerge(1599, 1600, false) && RM_FireEcoKernel.BurrowMayEmerge(1600, 1600, false), "BurrowMayEmerge: hold boundary");
                Check(!RM_FireEcoKernel.BurrowMayEmerge(9000, 1600, true), "BurrowMayEmerge: hold over but fire near");
                // BURROWER_FLEES_LARGE_FIRE: a burrower never flees fire; domed it flees nothing; any other animal keeps vanilla.
                for (int m = 0; m < 16; m++)
                {
                    bool bur = (m & 1) != 0, domed = (m & 2) != 0, fromFire = (m & 4) != 0, would = (m & 8) != 0;
                    int answer = !bur ? 0 : domed ? 1 : !fromFire ? 0 : would ? 2 : 1;
                    Check(RM_FireEcoKernel.BurrowerFleeAnswer(bur, domed, fromFire, would) == answer, "BurrowerFleeAnswer table " + m);
                }
                // PYRE_BURROWERS_DIAGNOSE_FLEE_BEFORE_DIVE: the dive nudge fires only for an idling would-dive burrower under a burn.
                for (int m = 0; m < 16; m++)
                {
                    bool burn = (m & 1) != 0, would = (m & 2) != 0, diving = (m & 4) != 0, idle = (m & 8) != 0;
                    Check(RM_FireEcoKernel.BurrowNudgeDue(burn, would, diving, idle, 5000, -1, 250) == (burn && would && !diving && idle), "BurrowNudgeDue table " + m);
                }
                Check(!RM_FireEcoKernel.BurrowNudgeDue(true, true, false, true, 5100, 5000, 250), "BurrowNudgeDue: inside the gap refuses");
                Check(RM_FireEcoKernel.BurrowNudgeDue(true, true, false, true, 5250, 5000, 250), "BurrowNudgeDue: gap elapsed");
                Check(RM_FireEcoKernel.BurrowNudgeDue(true, true, false, true, 10, 90000, 250), "BurrowNudgeDue: a record from another game is expired");
                // RIMMANDRAKE_FIX_PYRE_ASHWALLOW_SHADE_DASH_BEATS_FIRE_DIVE: a shade dash and a drink are moves the pawn finishes out
                // of range, so the dive starts over them outright, as over grazing and sleep; idle jobs re-ask the tree; a flee is left
                // to RM_BurrowHeatReaction; an unknown or empty job is left alone.
                string[] diveOver = { "Ingest", "LayDown", "RM_ShadeDash", "RM_DrinkFromTerrain" };
                string[] reaskOver = { "GotoWander", "Wait_Wander", "Wait_MaintainPosture", "Wait" };
                string[] leftAlone = { "Flee", "FleeAndCower", "RM_Burrow", "Goto", "AttackMelee", "", "rm_shadedash", "Ingest " };
                foreach (string j in diveOver) Check(RM_FireEcoKernel.BurrowerNudgeKind(j) == RM_FireEcoKernel.NudgeDiveOutright, "BurrowerNudgeKind dives over " + j);
                foreach (string j in reaskOver) Check(RM_FireEcoKernel.BurrowerNudgeKind(j) == RM_FireEcoKernel.NudgeReask, "BurrowerNudgeKind re-asks over " + j);
                foreach (string j in leftAlone) Check(RM_FireEcoKernel.BurrowerNudgeKind(j) == RM_FireEcoKernel.NudgeNone, "BurrowerNudgeKind leaves '" + j + "' alone");
                Check(RM_FireEcoKernel.BurrowerNudgeKind(null) == RM_FireEcoKernel.NudgeNone, "BurrowerNudgeKind: null job name");
                // mechanics_switch_plain_no_biome: a grass fire on vanilla Soil dusts ash and stamps its burn on any map, the Pyrelands
                // or a temperate forest alike; only the fire-ecology switches turn it off. Composed exactly as the fire-tick hook
                // composes it (ScorchableHere(usable, terrain)).
                foreach (string ground in new[] { "Soil", "SoilRich", "Sand", "Gravel", "RM_FE_Ash_Deep", "RM_FE_Ground_Ash" })
                    for (int m = 0; m < 2; m++)
                    {
                        bool usable = m == 1;
                        bool here = RM_FireEcoKernel.ScorchableHere(usable, ground);
                        Check(here == usable, $"ScorchableHere on {ground}, switches {usable}: {here}, spec {usable}");
                        Check(RM_FireEcoKernel.FireTickMayRoll(true, true, true, true, false, here) == usable, "grass fire ash/fruit roll on " + ground);
                        Check(RM_FireEcoKernel.BurnStampMay(true, true, true, false, here) == usable, "grass fire burn stamp on " + ground);
                    }
                // A plant spawns natively only in its own biome (owner, 2026-12-05): the scorch-fruit roll and yesterday's fire's
                // sprouts read the biome's nativeFirePlants trait through NativePlantSpawn; a player may still plant or carry one elsewhere.
                for (int m = 0; m < 4; m++)
                {
                    bool on = (m & 1) != 0, home = (m & 2) != 0;
                    Check(RM_FireEcoKernel.NativePlantSpawn(on, home) == (on && home), "NativePlantSpawn table " + m);
                }
                // Composed as the fire tick composes it: a grass fire on scorchable ground on a map whose biome lacks the trait (a
                // temperate forest) still dusts ash when dusting is on, and never rolls fruit; on the Pyrelands both roll.
                foreach (string ground in new[] { "Soil", "SoilRich", "Sand", "Gravel", "RM_FE_Ash_Deep", "RM_FE_Ground_Ash" })
                    for (int m = 0; m < 8; m++)
                    {
                        bool ashOn = (m & 1) != 0, fruitOn = (m & 2) != 0, home = (m & 4) != 0;
                        bool here = RM_FireEcoKernel.ScorchableHere(true, ground);
                        bool fruitNative = RM_FireEcoKernel.NativePlantSpawn(fruitOn, home);
                        Check(fruitNative == (fruitOn && home), $"fruit roll on {ground}: switch {fruitOn}, home biome {home}: {fruitNative}");
                        Check(RM_FireEcoKernel.FireTickMayRoll(true, ashOn, fruitNative, true, false, here) == (ashOn || (fruitOn && home)),
                            $"fire tick on {ground}: ash {ashOn}, fruit {fruitOn}, home biome {home}");
                    }
                Check(!RM_FireEcoKernel.ScorchableHere(true, "Concrete") && !RM_FireEcoKernel.ScorchableHere(false, "RM_FE_Ash_Deep")
                    && RM_FireEcoKernel.ScorchableHere(true, "RM_FE_Ash_Deep") && !RM_FireEcoKernel.ScorchableHere(true, null), "ScorchableHere corners");
                // Black rain is biome DATA (RM_PyrelandsBiomeTraits.ordinaryRainFallsBlack): an ordinary rain the biome's trait turns
                // black, with the mod on; any other weather, a biome without the trait or the mod off keeps it.
                string[] weathers = { "Rain", "FoggyRain", "RainyThunderstorm", "TorrentialRain", "Clear", "Fog", "DryThunderstorm", "RM_FE_BlackRain", "rain", "", null };
                foreach (string w in weathers)
                    for (int m = 0; m < 4; m++)
                    {
                        bool trait = (m & 1) != 0, on = (m & 2) != 0;
                        bool ordinary = w != null && Array.IndexOf(RM_FireEcoKernel.OrdinaryRainDefNames, w) >= 0;
                        Check(RM_FireEcoKernel.RainBecomesBlackRain(w, trait, on) == (trait && on && ordinary), $"RainBecomesBlackRain {w ?? "null"} trait {trait} on {on}");
                    }
                // The Burn's own rain (bar burn_line_walks: "never most of the map"; visit 1, 2026-12-10, burn_line_f1: a dry roll at
                // the hand-back and the Burn burned 0.80 of the open ground by day 3). A large fire under a dry, unforced sky counts its
                // hours on a map whose biome's fire makes its own rain, with the mod and the switch on; any other state resets the
                // count. The count reaching the hours draws black rain; hours 0 never does.
                {
                    bool g = r.Next(4) != 0, en = r.Next(4) != 0, trait = r.Next(4) != 0, large = r.Next(3) != 0, wet = r.Next(3) == 0, forced = r.Next(5) == 0;
                    int dry = r.Next(40000), beat = r.Next(500);
                    int next = RM_FireEcoKernel.BurnDryTicks(g, en, trait, large, wet, forced, dry, beat);
                    bool counts = g && en && trait && large && !wet && !forced;
                    Check(next == (counts ? dry + beat : 0), $"BurnDryTicks {next}: gate {g} switch {en} trait {trait} large {large} wet {wet} forced {forced} dry {dry} beat {beat}");
                    float hours = (float)(r.NextDouble() * 12.0);
                    bool due = RM_FireEcoKernel.BurnDrawsRain(next, hours);
                    Check(due == (hours > 0f && next > 0 && next >= hours * 2500f), $"BurnDrawsRain {due}: dry {next} hours {hours}");
                    Check(!RM_FireEcoKernel.BurnDrawsRain(1000000, 0f) && RM_FireEcoKernel.BurnDrawsRain(7500, 3f) && !RM_FireEcoKernel.BurnDrawsRain(7499, 3f),
                          "BurnDrawsRain corners: hours 0 never; 3 h at 7,500 ticks");
                    // Vanilla's WeatherDeciderTick quarters the current weather's duration while a large fire burns: right for a dry sky
                    // (the decider looks for rain sooner), wrong for the rain itself (black rain 2,500~6,000 ended in 625~1,500 ticks,
                    // burn_line_c3: 0.19 -> 0.47 in a day on a black-rain roll). The rain runs its own duration while the fire burns.
                    bool rainNow = r.Next(2) == 0, forcedOther = r.Next(5) == 0;
                    int dur = 2500 + r.Next(3500), age = r.Next(8000);
                    bool holds = RM_FireEcoKernel.RainOutlastsBurn(g, en, trait, rainNow, large, forcedOther, age, dur);
                    Check(holds == (g && en && trait && rainNow && large && !forcedOther && age <= dur),
                          $"RainOutlastsBurn {holds}: gate {g} switch {en} trait {trait} rain {rainNow} large {large} forced {forcedOther} age {age} dur {dur}");
                    Check(RM_FireEcoKernel.RainOutlastsBurn(true, true, true, true, true, false, 1500, 2500)
                          && !RM_FireEcoKernel.RainOutlastsBurn(true, true, true, true, true, false, 2501, 2500)
                          && !RM_FireEcoKernel.RainOutlastsBurn(true, true, true, false, true, false, 10, 2500),
                          "RainOutlastsBurn corners: a quartered black rain (age 1,500 of 2,500) still falls; past its duration it ends; a dry sky is vanilla's");
                    Check(RM_FireEcoKernel.BurnRainHoursDefault > 0f && RM_FireEcoKernel.BurnRainHoursDefault * 2500f <= 15000f,
                          "BurnRainHoursDefault " + RM_FireEcoKernel.BurnRainHoursDefault + " h: a Burn under a dry sky must draw rain inside 6 hours (visit 1: 0.11 of the open ground in 10,000 ticks of dry burning)");
                }
                Check(RM_FireEcoKernel.IsPyrelandsGround("RM_FE_Anything") && !RM_FireEcoKernel.IsPyrelandsGround("RM_FE") && !RM_FireEcoKernel.IsPyrelandsGround("rm_fe_x") && !RM_FireEcoKernel.IsPyrelandsGround(null), "IsPyrelandsGround prefix");
                Check(RM_FireEcoKernel.IsScorchableGround("RM_FE_Ground_Ash") && RM_FireEcoKernel.IsScorchableGround("SoilRich") && RM_FireEcoKernel.IsScorchableGround("RM_FE_Ash_Deep") && !RM_FireEcoKernel.IsScorchableGround("SandX") && !RM_FireEcoKernel.IsScorchableGround("RM_FE") && !RM_FireEcoKernel.IsScorchableGround(null), "IsScorchableGround");
                Check(RM_FireEcoKernel.DustChance(0.02f, 15) == 0.02f * 15 && RM_FireEcoKernel.UnderFruitCap(39, 40) && !RM_FireEcoKernel.UnderFruitCap(40, 40), "dust chance / fruit cap");

                // The drift field (map s polka dots, 2026-11-07): about a fifth of a scar holds ash whatever the noise's spread,
                // with ~10% lee/rim cells, monotonic in the noise, a bonus never lowers it, never past 3.
                int ns = 400 + r.Next(2000), shape = r.Next(3);
                float[] samples = new float[ns];
                for (int i = 0; i < ns; i++)
                {
                    double u = r.NextDouble();
                    samples[i] = shape == 0 ? (float)(u * 2 - 1) : shape == 1 ? (float)((r.NextDouble() + u + r.NextDouble() - 1.5) / 1.5) : (float)(u * u * u);
                }
                float[] kept = (float[])samples.Clone();
                RM_DriftCuts cuts = RM_FireEcoKernel.DriftCuts(samples);
                Check(cuts.Pool <= cuts.Fringe && cuts.Fringe <= cuts.Bank && cuts.Bank <= cuts.Core, "drift cuts out of order");
                int holding = 0;
                for (int i = 0; i < ns; i++)
                {
                    bool lee = r.Next(20) == 0, edge = r.Next(20) == 0;
                    int t0 = RM_FireEcoKernel.DriftTarget(kept[i], cuts, false, false);
                    int tb = RM_FireEcoKernel.DriftTarget(kept[i], cuts, lee, edge);
                    Check(t0 >= 0 && tb >= t0 && tb <= RM_FireEcoKernel.DriftTargetMax, "drift target out of range or lowered by a bonus");
                    Check(RM_FireEcoKernel.DriftTarget(kept[i] + 0.05f, cuts, false, false) >= t0, "drift target not monotonic in noise");
                    if (tb > 0) holding++;
                }
                float share = (float)holding / ns;
                Check(share >= 0.15f && share <= 0.30f, "scar ash share " + share + " outside 15-30% (shape " + shape + ")");
                RM_DriftCuts none = RM_FireEcoKernel.DriftCuts(new float[0]);
                Check(RM_FireEcoKernel.DriftTarget(1e6f, none, true, true) == 0, "an empty field laid ash");
                float have = (float)r.NextDouble(); int wantAsh = r.Next(4);
                float step = RM_FireEcoKernel.ScarAshStep(have, wantAsh), laid = RM_FireEcoKernel.ScarAshLaid(have, wantAsh);
                float wantD = wantAsh * RM_FireEcoKernel.AshDepthPerLevel;
                Check(step >= have && (step <= wantD + 1e-5f || step == have), "scar ash thinned or thickened past its target");
                Check(step - have <= RM_FireEcoKernel.AshDepthPerLevel + 1e-5f, "a dusting laid more than one drift level");
                Check(laid == Math.Max(have, wantD), "a laid scar thinned a deeper drift or missed its target");

                // Ash on sand: wear off an ash map is vanilla's, on one half of it dry plus the rain's wash; the cover's opacity and
                // the grass dust rise with depth.
                float rainA = (float)r.NextDouble() * 1.5f, dA = (float)r.NextDouble(), dB = dA + (float)r.NextDouble() * (1f - dA);
                Check(RM_FireEcoKernel.OutdoorSandWear(false, rainA) == RM_FireEcoKernel.VanillaSandWear, "a non-ash map's sand wear is not vanilla's");
                Check(RM_FireEcoKernel.OutdoorSandWear(true, 0f) < RM_FireEcoKernel.VanillaSandWear, "dry ash wears as fast as vanilla sand");
                Check(RM_FireEcoKernel.OutdoorSandWear(true, rainA) >= RM_FireEcoKernel.OutdoorSandWear(true, 0f), "rain slowed the ash's wear");
                Check(RM_FireEcoKernel.AshCoverOpacity(dB) >= RM_FireEcoKernel.AshCoverOpacity(dA) && RM_FireEcoKernel.AshCoverOpacity(dB) <= 1f,
                      "ash cover opacity not monotonic or above 1");
                Check(RM_FireEcoKernel.AshCoverOpacity(RM_FireEcoKernel.AshVisibleDepth * 0.99f) == 0f, "ash below the visible depth drew");
                Check(RM_FireEcoKernel.AshDustLevel(dB) >= RM_FireEcoKernel.AshDustLevel(dA), "grass dust not monotonic in depth");
            });
        }

        // ════════════════════════ units ════════════════════════
        // ════════════════════════ ash on sand, in play terms ════════════════════════
        // Owner by card 2026-11-08, "Rebuild ash on vanilla sand?" -> "Yes". One open-sky cell per noise sample, visited on vanilla's
        // schedule (SteadyEnvironmentEffects: 0.0006 of the map a tick, so every ~1,667 ticks, 1.5 visits a game hour), each visit
        // doing what vanilla does with the rate PyrelandsAsh.Postfix_SandRate composes and the wear Prefix_AddDepth puts in:
        // sand falling (rate > 0.001) adds 0.046 x rate x noise(0.5..1), otherwise the cell wears. The rate and wear come from the
        // kernel exactly as the caller asks for them; the vanilla side is written out from the decompile, literal for literal.
        private const float VanillaFall = 0.046f, VanillaWear = 1f / 180f, VisitsPerHour = 2500f / (1f / 0.0006f);

        private static float VanillaVisit(float depth, float sandRate, float noise)
        {
            float d = sandRate > 0.001f ? depth + VanillaFall * sandRate * noise : depth - VanillaWear;
            return d < 0f ? 0f : d > 1f ? 1f : d;
        }

        private static float OurVisit(float depth, float otherSandRate, float ashWeatherRate, bool ashMap, float rainRate, float noise, float mult = 1f)
        {
            float rate = otherSandRate + RM_FireEcoKernel.AshWeatherSandRate(ashWeatherRate, ashMap, true, mult);
            float d = rate > 0.001f ? depth + VanillaFall * rate * noise : depth - RM_FireEcoKernel.OutdoorSandWear(ashMap, rainRate);
            return d < 0f ? 0f : d > 1f ? 1f : d;
        }

        private static List<string> AshScenario()
        {
            var fails = new List<string>();
            try
            {
                const int cells = 400;
                const float AshFallRate = 1.2f, SandstormRate = 1.6f, BlackRainRate = 1.1f;   // AshFall.xml, Odyssey Sandstorm, BlackRain.xml
                var rng = new Random(20261108);
                var noise = new float[cells];
                for (int i = 0; i < cells; i++) noise[i] = 0.5f + 0.5f * (float)rng.NextDouble();
                int Visits(float hours) => (int)Math.Round(hours * VisitsPerHour);
                float Mean(float[] a) { double t = 0; foreach (float v in a) t += v; return (float)(t / a.Length); }

                // 1. A Pyrelands map under ash fall for twelve hours: every open cell holds ash, piled at about heavy snow's pace.
                var ash = new float[cells];
                for (int v = 0; v < Visits(12f); v++)
                    for (int i = 0; i < cells; i++) ash[i] = OurVisit(ash[i], 0f, AshFallRate, true, 0f, noise[i]);
                Cases++;
                float m12 = Mean(ash);
                int bare = 0; foreach (float d in ash) if (d < RM_FireEcoKernel.AshVisibleDepth) bare++;
                Check(bare == 0, $"after 12 hours of ash fall {bare} of {cells} open cells hold no ash");
                Check(m12 / 12f >= 0.03f && m12 / 12f <= 0.07f, $"ash fall piled {m12 / 12f:0.000} a game hour; heavy snow piles ~0.049");
                var hardSnow = new float[cells];
                for (int v = 0; v < Visits(12f); v++)
                    for (int i = 0; i < cells; i++) hardSnow[i] = VanillaVisit(hardSnow[i], 1.2f, noise[i]);   // SnowHard's snowRate, snow's formula
                Check(Math.Abs(m12 - Mean(hardSnow)) < 1e-4f, $"ash fall {m12:0.000} after 12 h does not match heavy snow {Mean(hardSnow):0.000}");

                // 2. Then a dry day: the ash stays (vanilla sand would have worn 0.2 off).
                for (int v = 0; v < Visits(24f); v++)
                    for (int i = 0; i < cells; i++) ash[i] = OurVisit(ash[i], 0f, 0f, true, 0f, noise[i]);
                Cases++;
                float m36 = Mean(ash);
                Check(m12 - m36 <= 0.11f && m12 - m36 >= 0.09f, $"a dry day took {m12 - m36:0.000} off the ash, want ~0.1 (vanilla sand: 0.2)");

                // 3. Then three hours of black rain: the ash is gone.
                for (int v = 0; v < Visits(3f); v++)
                    for (int i = 0; i < cells; i++) ash[i] = OurVisit(ash[i], 0f, 0f, true, BlackRainRate, noise[i]);
                Cases++;
                int left = 0; foreach (float d in ash) if (d >= RM_FireEcoKernel.AshVisibleDepth) left++;
                Check(left == 0, $"after 3 hours of black rain {left} of {cells} cells still hold ash");

                // 4. A desert map (no fire ecology): twelve hours of sandstorm, then a day clear, exactly as vanilla.
                var ours = new float[cells]; var vanilla = new float[cells];
                for (int v = 0; v < Visits(36f); v++)
                {
                    bool storm = v < Visits(12f);
                    for (int i = 0; i < cells; i++)
                    {
                        ours[i] = OurVisit(ours[i], storm ? SandstormRate : 0f, 0f, false, 0f, noise[i]);
                        vanilla[i] = VanillaVisit(vanilla[i], storm ? SandstormRate : 0f, noise[i]);
                    }
                }
                Cases++;
                for (int i = 0; i < cells; i++)
                {
                    if (ours[i] != vanilla[i]) { Check(false, $"desert sand cell {i}: {ours[i]} where vanilla has {vanilla[i]}"); break; }
                }
                Check(Mean(vanilla) > 0f, "the desert control laid no sand: the scenario is blind");

                // 5. Ash fall forced onto that desert map: it lays nothing (its sand would be drawn as sand, beige).
                var forced = new float[cells];
                for (int v = 0; v < Visits(12f); v++)
                    for (int i = 0; i < cells; i++) forced[i] = OurVisit(forced[i], 0f, AshFallRate, false, 0f, noise[i]);
                Cases++;
                Check(Mean(forced) == 0f, $"ash fall on a map that does not draw ash laid {Mean(forced):0.000}");

                // 6. The rate setting at 2x lays twice the first hour's ash.
                float one = 0f, two = 0f;
                for (int v = 0; v < Visits(1f); v++) { one = OurVisit(one, 0f, AshFallRate, true, 0f, 0.75f); two = OurVisit(two, 0f, AshFallRate, true, 0f, 0.75f, 2f); }
                Cases++;
                Check(one > 0f && Math.Abs(two - 2f * one) < 1e-5f, $"2x ash fall laid {two:0.0000} against 1x {one:0.0000}");
                Console.WriteLine($"ash scenario: 12 h ash fall mean {m12:0.000} ({m12 / 12f:0.000}/h, heavy snow {Mean(hardSnow) / 12f:0.000}/h), after a dry day {m36:0.000}, "
                                  + $"after 3 h black rain {Mean(ash):0.000}; desert sand {Mean(vanilla):0.000} = vanilla");
            }
            catch (Exception e) { fails.Add("ash scenario: " + e.Message); }
            return fails;
        }

        // RIMMANDRAKE_TRIPLE_FIREHAWK_REACH_PREFERS_FARTHEST_FUEL: the fire-hawk's sortie pick (RM_FireHawkKernel). Owner, 2026-11-13:
        // "Carry distance should actually be anywhere on the map, unlimited. To the largest fuel source easily found." Fixed synthetic
        // maps for each clause, then random maps checked against a brute-force reading of the rule written here, cell by cell.
        // A synthetic map: rects of one kind each, later rects over earlier. F fuel, R roofed fuel, G fogged fuel, S sprouts, N
        // burnt (a plant that will not burn), U fuel the hawk cannot reach, * fire, . bare.
        private sealed class HawkMap
        {
            public int Sx, Sz;
            public char[] K;
            public HawkMap(int sx, int sz, params (char k, int x, int z, int w, int h)[] rects)
            {
                Sx = sx; Sz = sz; K = Enumerable.Repeat('.', sx * sz).ToArray();
                foreach (var r in rects)
                    for (int x = r.x; x < r.x + r.w; x++)
                        for (int z = r.z; z < r.z + r.h; z++)
                            if (x >= 0 && z >= 0 && x < sx && z < sz) K[z * sx + x] = r.k;
            }
            public char At(int x, int z) => K[z * Sx + x];
            public bool Fuel(int x, int z)
            {
                char k = At(x, z);
                bool plant = k == 'F' || k == 'R' || k == 'G' || k == 'U' || k == 'S' || k == 'N';
                return RM_FireHawkKernel.MapFuelCell(plant && k != 'N', !plant ? -1f : k == 'S' ? 0.1f : 0.8f, 0.25f, k == '*', k == 'G', k == 'R');
            }
            public bool Reach(int x, int z) => At(x, z) != 'U';
            public IEnumerable<int> Fires() => Enumerable.Range(0, K.Length).Where(i => K[i] == '*');
        }

        // The whole pipeline the mod runs (JobGiver_RUT_FireHawkCarryEmber.TryFindFuelOnTheMap), on a synthetic map. -> (x, z) or (-1, -1).
        private static (int x, int z) HawkPick(HawkMap m, int bucket, int srcX, int srcZ, int tries = 48)
        {
            int[] fuel = RM_FireHawkKernel.BucketFuel(m.Sx, m.Sz, bucket, m.Fuel);
            bool[] fire = RM_FireHawkKernel.FireBuckets(m.Sx, m.Sz, bucket, m.Fires());
            int c = RM_FireHawkKernel.PickDrop(m.Sx, m.Sz, bucket, fuel, fire, srcX, srcZ, m.Fuel, (x, z) => m.Fuel(x, z) && m.Reach(x, z), tries);
            return c < 0 ? (-1, -1) : (c % m.Sx, c / m.Sx);
        }

        private static bool In((int x, int z) c, int x, int z, int w, int h) => c.x >= x && c.z >= z && c.x < x + w && c.z < z + h;

        // The rule read naively, straight from the cells (no bucket arrays): the reference the random maps are checked against.
        private static (int x, int z) HawkNaive(HawkMap m, int b, int srcX, int srcZ, int tries)
        {
            int bw = (m.Sx + b - 1) / b, bh = (m.Sz + b - 1) / b, sbx = srcX / b, sbz = srcZ / b;
            var cand = new List<(int bx, int bz, int score, int far)>();
            for (int bz = 0; bz < bh; bz++)
                for (int bx = 0; bx < bw; bx++)
                {
                    int own = 0, score = 0; bool burning = false;
                    for (int x = Math.Max(0, (bx - 1) * b); x < Math.Min(m.Sx, (bx + 2) * b); x++)
                        for (int z = Math.Max(0, (bz - 1) * b); z < Math.Min(m.Sz, (bz + 2) * b); z++)
                        {
                            bool f = m.Fuel(x, z);
                            if (f) score++;
                            if (f && x / b == bx && z / b == bz) own++;
                            if (m.At(x, z) == '*') burning = true;
                        }
                    if (own > 0 && !burning) cand.Add((bx, bz, score, (bx - sbx) * (bx - sbx) + (bz - sbz) * (bz - sbz)));
                }
            int used = 0;
            foreach (var c in cand.OrderByDescending(c => c.score).ThenByDescending(c => c.far).ThenBy(c => c.bz * bw + c.bx))
            {
                var best = (x: -1, z: -1); int bestN = -1, bestD = 0;
                for (int z = c.bz * b; z < Math.Min(m.Sz, (c.bz + 1) * b); z++)
                    for (int x = c.bx * b; x < Math.Min(m.Sx, (c.bx + 1) * b); x++)
                    {
                        if (!m.Fuel(x, z)) continue;
                        int n = 0;
                        for (int ax = -1; ax <= 1; ax++) for (int az = -1; az <= 1; az++)
                            { int nx = x + ax, nz = z + az; if (nx >= 0 && nz >= 0 && nx < m.Sx && nz < m.Sz && m.Fuel(nx, nz)) n++; }
                        int dx = 2 * x + 1 - (2 * c.bx * b + b), dz = 2 * z + 1 - (2 * c.bz * b + b), d = dx * dx + dz * dz;
                        if (n > bestN || (n == bestN && d < bestD)) { best = (x, z); bestN = n; bestD = d; }
                    }
                if (best.x < 0) continue;
                if (used >= tries) break;
                used++;
                if (m.Reach(best.x, best.z)) return best;
            }
            return (-1, -1);
        }

        private static List<string> Hawk(int n, int seed, bool requireBothOutcomes)
        {
            var fails = new List<string>();
            try
            {
                Cases++;
                float scan = T.F("FireHawkScanRadius");
                int bucket = T.I("FireHawkFuelBucket");
                Check(scan == 54f, "FireHawkScanRadius is " + scan + ", ruled 54 (18 x3)");
                Check(!T.Has("FireHawkSpreadDistance"), "FireHawkSpreadDistance still exists: the carry is ruled unlimited ('anywhere on the map')");
                Check(bucket >= 4 && bucket <= 16, "FireHawkFuelBucket is " + bucket + " cells, outside the 4..16 a coarse fuel map means");
                Check(T.I("FireHawkFuelRefreshTicks") > 0 && T.I("FireHawkFuelRefreshTicks") <= T.I("FireHawkCooldownTicks"),
                      "the cached fuel map must refresh at least once per sortie cooldown");
                // The blaze: a fire-hawk skips vanilla's large-fire flee (JobGiver_AnimalFlee: 60 fires) while its spread is on,
                // never a close-danger flee (minFires 1), never another pawn's, never with its spread off.
                Check(RM_FireHawkKernel.SkipsLargeFireFlee(true, true, 60), "a fire-hawk with its spread on must skip the large-fire flee (60 fires)");
                Check(!RM_FireHawkKernel.SkipsLargeFireFlee(true, true, 1), "a fire-hawk keeps the close-danger flee (1 fire)");
                Check(!RM_FireHawkKernel.SkipsLargeFireFlee(false, true, 60), "any other pawn keeps the large-fire flee");
                Check(!RM_FireHawkKernel.SkipsLargeFireFlee(true, false, 60), "a fire-hawk with its spread off keeps vanilla's flee");
                // Spread-only: a fire outside the scan circle is no fire at all.
                Check(RM_FireHawkKernel.FireInScan(54, 0, scan) && RM_FireHawkKernel.FireInScan(38, 38, scan) && RM_FireHawkKernel.FireInScan(0, 0, scan),
                      "a fire inside 54 cells must be seen");
                Check(!RM_FireHawkKernel.FireInScan(55, 0, scan) && !RM_FireHawkKernel.FireInScan(39, 39, scan) && !RM_FireHawkKernel.FireInScan(0, -60, scan),
                      "a fire beyond 54 cells must not be seen (spread-only: no fire in range, no sortie)");
                // The drop's last check: flammable, grown, nothing burning on or beside it.
                Check(RM_FireHawkKernel.FuelledDrop(true, true, 0.6f, 0.25f, false), "grown flammable grass with no fire beside it is fuel");
                Check(!RM_FireHawkKernel.FuelledDrop(true, true, 0.6f, 0.25f, true), "a cell already burning (or beside a fire) is not fuel");
                Check(!RM_FireHawkKernel.FuelledDrop(true, false, 0.6f, 0.25f, false), "a non-flammable cell is not fuel");
                Check(!RM_FireHawkKernel.FuelledDrop(false, true, 0.6f, 0.25f, false), "a cell off the map is not fuel");
                // The map's fuel cell: easily found means not fogged and not under a roof.
                Check(RM_FireHawkKernel.MapFuelCell(true, 0.8f, 0.25f, false, false, false), "open grown flammable grass is map fuel");
                Check(!RM_FireHawkKernel.MapFuelCell(true, 0.8f, 0.25f, false, true, false), "fogged grass is not easily found");
                Check(!RM_FireHawkKernel.MapFuelCell(true, 0.8f, 0.25f, false, false, true), "roofed grass is not easily found");
                Check(!RM_FireHawkKernel.MapFuelCell(true, 0.8f, 0.25f, true, false, false), "burning grass is not fuel");
                Check(!RM_FireHawkKernel.MapFuelCell(false, 0.8f, 0.25f, false, false, false) && !RM_FireHawkKernel.MapFuelCell(true, -1f, 0.25f, false, false, false)
                      && !RM_FireHawkKernel.MapFuelCell(true, 0.1f, 0.25f, false, false, false), "burnt plants, bare ground and sprouts are not fuel");

                const int B = 8;
                var fireAt = ('*', 4, 4, 4, 4);
                var nearP = ('F', 20, 4, 4, 4);                 // 16 cells, ~16 cells from the fire
                // 1. One big far patch and one small near patch: the far one, ~270 cells away on a 250 map (no carry limit).
                var c1 = HawkPick(new HawkMap(250, 250, fireAt, nearP, ('F', 200, 200, 30, 30)), B, 5, 5);
                Check(In(c1, 200, 200, 30, 30), "big far patch + small near patch: picked " + c1 + ", not the far 30x30");
                var c1b = HawkPick(new HawkMap(250, 250, fireAt, nearP), B, 5, 5);
                Check(In(c1b, 20, 4, 4, 4), "the small near patch alone must be picked (else case 1 proves nothing): " + c1b);
                // 2. All fuel burnt (or only sprouts): no target.
                var c2 = HawkPick(new HawkMap(250, 250, fireAt, ('N', 20, 4, 4, 4), ('N', 200, 200, 30, 30), ('S', 100, 100, 20, 20)), B, 5, 5);
                Check(c2.x == -1, "all fuel burnt: picked " + c2);
                // 3. The best bucket roofed or fogged: skipped, the open near patch wins.
                var c3 = HawkPick(new HawkMap(250, 250, fireAt, nearP, ('R', 200, 200, 30, 30)), B, 5, 5);
                Check(In(c3, 20, 4, 4, 4), "roofed big patch must be skipped: picked " + c3);
                var c3b = HawkPick(new HawkMap(250, 250, fireAt, nearP, ('G', 200, 200, 30, 30)), B, 5, 5);
                Check(In(c3b, 20, 4, 4, 4), "fogged big patch must be skipped: picked " + c3b);
                // 4. Empty map, with and without the fire; a 0-cell-wide map does not throw.
                Check(HawkPick(new HawkMap(64, 64), B, 5, 5).x == -1, "an empty map gave a target");
                Check(HawkPick(new HawkMap(64, 64, fireAt), B, 5, 5).x == -1, "a map holding only the fire gave a target");
                Check(HawkPick(new HawkMap(0, 0), B, 0, 0).x == -1, "a 0x0 map gave a target");
                // 5. A single cell of fuel: that cell, wherever it is; beside the blaze (inside the fire's bucket block): none.
                var c5 = HawkPick(new HawkMap(250, 250, fireAt, ('F', 247, 3, 1, 1)), B, 5, 5);
                Check(c5 == (247, 3), "a single far fuel cell must be the target: " + c5);
                Check(HawkPick(new HawkMap(250, 250, fireAt, ('F', 12, 12, 1, 1)), B, 5, 5).x == -1, "fuel inside the burning block is not a drop");
                // 6. Ties: equal patches, the one farther from the fire; equally far too, the lower bucket index; the same answer twice.
                var tieFar = HawkPick(new HawkMap(250, 250, ('*', 0, 0, 2, 2), ('F', 40, 0, 8, 8), ('F', 160, 0, 8, 8)), B, 0, 0);
                Check(In(tieFar, 160, 0, 8, 8), "equal patches must tie-break to the farther: " + tieFar);
                var tieMap = new HawkMap(250, 250, ('*', 0, 0, 2, 2), ('F', 40, 0, 8, 8), ('F', 0, 40, 8, 8));
                var t1 = HawkPick(tieMap, B, 0, 0); var t2 = HawkPick(tieMap, B, 0, 0);
                Check(t1 == (43, 3) && t1 == t2, "an exact tie must be deterministic: lower bucket, its densest cell nearest the centre, lowest index (want (43, 3)): " + t1 + " / " + t2);
                // Largest, not densest: a big half-full patch beats a small full one.
                var sparse = new HawkMap(250, 250, fireAt, ('F', 100, 100, 8, 8));
                for (int x = 180; x < 220; x++) for (int z = 180; z < 220; z++) if ((x + z) % 2 == 0) sparse.K[z * 250 + x] = 'F';
                var cs = HawkPick(sparse, B, 5, 5);
                Check(In(cs, 180, 180, 40, 40), "a 40x40 half-full patch must beat a full 8x8: " + cs);
                // 7. The best patch out of reach: the next; with one reach try only: none.
                var c7 = HawkPick(new HawkMap(250, 250, fireAt, nearP, ('U', 200, 200, 30, 30)), B, 5, 5);
                Check(In(c7, 20, 4, 4, 4), "an unreachable best patch must give way to the next: " + c7);
                Check(HawkPick(new HawkMap(250, 250, fireAt, nearP, ('U', 200, 200, 30, 30)), B, 5, 5, 1).x == -1,
                      "the reach-try budget must end the search");

                // Random maps against the naive reading.
                var r = new Random(seed);
                int picked = 0, none = 0;
                for (int c = 0; c < n; c++)
                {
                    Cases++;
                    int sx = 8 + r.Next(90), sz = 8 + r.Next(90), b = 4 + r.Next(9);
                    var rects = new List<(char, int, int, int, int)>();
                    string kinds = "FFFFRGSNU*.";
                    int k = r.Next(12);
                    for (int i = 0; i < k; i++)
                        rects.Add((kinds[r.Next(kinds.Length)], r.Next(sx), r.Next(sz), 1 + r.Next(Math.Max(1, sx / 2)), 1 + r.Next(Math.Max(1, sz / 2))));
                    var m = new HawkMap(sx, sz, rects.ToArray());
                    for (int i = 0; i < m.K.Length; i++) if (r.NextDouble() < 0.02) m.K[i] = "F*U"[r.Next(3)];
                    int srcX = r.Next(sx), srcZ = r.Next(sz), tries = r.Next(8) == 0 ? 1 + r.Next(3) : 48;
                    var got = HawkPick(m, b, srcX, srcZ, tries);
                    var want = HawkNaive(m, b, srcX, srcZ, tries);
                    Check(got == want, $"map {c} ({sx}x{sz}, bucket {b}, fire src {srcX},{srcZ}, tries {tries}): picked {got}, the rule says {want}");
                    if (got.x >= 0) { Check(m.Fuel(got.x, got.z) && m.Reach(got.x, got.z), $"map {c}: picked {got} is not lawful fuel"); picked++; }
                    else none++;
                    Steps++;
                }
                if (requireBothOutcomes)
                    Check(picked > 0 && none > 0, $"hawk maps are blind: {picked} picked, {none} without a target");
                Console.WriteLine($"hawk: scan {scan}, carry unlimited, fuel bucket {bucket}; random maps picked {picked} / no target {none}");
            }
            catch (Exception e) { fails.Add("hawk: " + e.Message); }
            return fails;
        }

        private static List<string> Units()
        {
            var fails = new List<string>();
            try
            {
                Cases++;
                Check(T.Count > 40, "PyrelandsTuning.cs parsed to only " + T.Count + " constants: the reader is blind");
                // FIRE_SCAN_DIAGNOSE_BIG_BURN_COST: the burrowed pawn's fire scan is due exactly once per interval for every pawn id
                // (negative and int.MaxValue included, near the int tick ceiling too), and the ids of one interval share it out.
                foreach (int iv in new[] { 2, 7, 30, 250 })
                {
                    foreach (int pid in new[] { 0, 1, 29, -1, -123456, int.MaxValue, int.MinValue, 987654321 })
                    {
                        foreach (int start in new[] { 0, 1, 59999, int.MaxValue - 3 * iv })
                        {
                            int due = 0;
                            for (int tk = start; tk < start + iv; tk++) if (RM_FireEcoKernel.BurrowEmergeCheckDue(tk, pid, iv)) due++;
                            Check(due == 1, "BurrowEmergeCheckDue: " + due + " checks in one interval " + iv + " pid " + pid + " start " + start);
                        }
                    }
                    for (int tk = 100; tk < 100 + iv; tk++)
                    {
                        int ids = 0;
                        for (int pid = 0; pid < iv; pid++) if (RM_FireEcoKernel.BurrowEmergeCheckDue(tk, pid, iv)) ids++;
                        Check(ids == 1, "BurrowEmergeCheckDue: " + ids + " of " + iv + " consecutive ids scan on tick " + tk);
                    }
                }
                Check(RM_FireEcoKernel.BurrowEmergeCheckDue(12345, 7, 1) && RM_FireEcoKernel.BurrowEmergeCheckDue(12345, 7, 0)
                      && RM_FireEcoKernel.BurrowEmergeCheckDue(12345, 7, -4), "BurrowEmergeCheckDue: interval <= 1 is every tick");
                Check(!RM_FireEcoKernel.FireScanByCells(0, 709) && !RM_FireEcoKernel.FireScanByCells(709, 709)
                      && RM_FireEcoKernel.FireScanByCells(710, 709) && !RM_FireEcoKernel.FireScanByCells(5000, 0),
                      "FireScanByCells: cells only when fires outnumber the disc's cells");
                // TakeFruitRollAt (the hook's closure-free path) agrees with TakeFruitRoll over every legal-mask of the 3x3.
                for (int mask = 0; mask < 512; mask++)
                {
                    var viaFunc = new HashSet<int>();
                    var viaAt = new HashSet<int>();
                    int mk = mask;
                    int a = RM_FireEcoKernel.TakeFruitRoll(viaFunc, 42, 100000, (dx, dz) =>
                    {
                        for (int q = 0; q < 9; q++) if (RM_FireEcoKernel.FruitSpotDx[q] == dx && RM_FireEcoKernel.FruitSpotDz[q] == dz) return (mk & (1 << q)) != 0;
                        return false;
                    });
                    int first = -1;
                    for (int q = 0; q < 9; q++) if ((mask & (1 << q)) != 0) { first = q; break; }
                    int b = RM_FireEcoKernel.TakeFruitRollAt(viaAt, 42, 100000, first);
                    Check(a == b && viaFunc.Count == viaAt.Count && viaAt.Count == (first >= 0 ? 1 : 0), "TakeFruitRollAt != TakeFruitRoll, mask " + mask);
                    Check(RM_FireEcoKernel.TakeFruitRollAt(viaAt, 42, 100000, 0) == -1 || first < 0, "TakeFruitRollAt: a fire rolled twice, mask " + mask);
                }
                Check(T.F("BurrowEmergeCheckIntervalTicks") >= 1 && T.F("BurrowEmergeCheckIntervalTicks") <= 60,
                      "BurrowEmergeCheckIntervalTicks outside 1..60: a burrower would surface over a second late");
                float cap = T.F("ArsonDebtCap");
                Check(T.F("ArsonDebtRaidThreshold") <= cap, "the default raid threshold is above the debt cap");
                Check(T.F("ArsonDebtPerPlayerFirePerCheck") > 0f && T.F("ArsonDebtDecayPerCheck") > 0f, "arson accrual or decay is not positive");
                Check(T.F("ArsonDebtDecayPerCheck") < T.F("ArsonDebtPerPlayerFirePerCheck") * 10f, "arson decay outpaces ten fires");
                Check(T.F("FireFrontMinDays") > 0f && T.F("FireFrontMinDays") <= T.F("FireFrontMaxDays"), "fire front days not ordered");
                Check(T.I("FireFrontWidthCells") >= 1 && T.I("FlameHarvestMinFires") >= 1 && T.I("FireRiteGroupMin") >= 1 && T.I("FireRiteGroupMin") <= T.I("FireRiteGroupMax"), "front width / harvest minimum / rite party size");
                Check(T.I("FireRaidGoodwillHit") < 0 && T.F("FireRaidPointsMin") > 0f && T.F("FireRaidPointsFactor") > 0f && T.F("FireRaidPointsFactor") <= 1f, "raid tuning");
                Check(T.F("FurnaceChargeSeekBelow") < T.F("FurnaceChargeAvoidAbove") && T.F("FurnaceChargeAvoidAbove") <= 1f && T.F("FurnaceChargeSeekBelow") > 0f, "charge hysteresis is not ordered inside (0,1]");
                Check(T.F("FurnaceBleedAmbientC") < T.F("FurnaceChargeAmbientC"), "the bleed and charge ambients overlap (no dead band)");
                Check(T.F("FurnaceChargeAmbientSpanC") > 0f && T.F("FurnaceBleedAmbientSpanC") > 0f, "a zero span would divide by zero");
                Check(T.I("StandingBurnRetryTicks") <= T.I("StandingBurnQuietTicks") && T.I("BurnWatchIntervalTicks") > 0, "standing-burn clock");
                Check(T.F("FireFrontFireSize") > 0f && T.F("SmoulderFireSize") > 0f, "fire sizes");
                // fire raid gate table
                for (int m = 0; m < 256; m++)
                {
                    bool en = (m & 1) != 0, bc = (m & 2) != 0, pw = (m & 4) != 0, tp = (m & 8) != 0, ho = (m & 16) != 0, hg = (m & 32) != 0, enough = (m & 64) != 0, big = (m & 128) != 0;
                    float thr = big ? 2000f : 400f, debt = enough ? Math.Min(thr, cap) : Math.Min(thr, cap) - 0.5f;
                    bool want = en && bc && pw && enough && tp && (ho || hg);
                    Check(RM_BurnKernel.RaidCanFire(en, bc, pw, debt, thr, cap, tp, ho, hg) == want, "RaidCanFire table " + m);
                    Check(RM_BurnKernel.HarvestCanFire(en, bc, pw, enough, 10, 10, tp, ho) == (en && bc && pw && enough && tp && !ho), "HarvestCanFire table " + m);
                }
                Check(RM_BurnKernel.EffectiveRaidThreshold(2000f, cap) == cap && RM_BurnKernel.EffectiveRaidThreshold(100f, cap) == 100f, "EffectiveRaidThreshold");
                Check(RM_BurnKernel.PlayerAttributed(true, true, true) && !RM_BurnKernel.PlayerAttributed(false, true, true) && !RM_BurnKernel.PlayerAttributed(true, false, true) && !RM_BurnKernel.PlayerAttributed(true, true, false), "PlayerAttributed");
                Check(RM_BurnKernel.RaidPlan(false, true, true) == RM_RaidPlan.Refuse && RM_BurnKernel.RaidPlan(true, true, false) == RM_RaidPlan.RaidNow && RM_BurnKernel.RaidPlan(true, false, true) == RM_RaidPlan.InsultFirst && RM_BurnKernel.RaidPlan(true, false, false) == RM_RaidPlan.Refuse, "RaidPlan table");
                Check(RM_BurnKernel.RaidPoints(0f, 1000f, 0.6f, 250f) == 600f && RM_BurnKernel.RaidPoints(100f, 0f, 0.6f, 250f) == 250f && RM_BurnKernel.RaidPoints(-5f, 100f, 0.6f, 250f) == 250f, "RaidPoints");
                // keep-alive and centroid corners
                // exact boundaries the random streams (all multiples of the watch interval) cannot land on
                Check(RM_BurnKernel.ArsonStep(0.2f, 0, 1f, cap, 0.5f) == 0f && RM_BurnKernel.ArsonStep(0f, 0, 1f, cap, 0.5f) == 0f && RM_BurnKernel.ArsonStep(cap, 1, 1f, cap, 0.5f) == cap, "ArsonStep clamps at 0 and at the cap");
                { int q = 0; Check(RM_BurnKernel.KeepAlive(0, ref q, 60, 120, 1100, 1000, 100) == RM_ReseedDecision.Quiet && RM_BurnKernel.KeepAlive(0, ref q, 60, 120, 1100, 1000, 100) == RM_ReseedDecision.Reseed && RM_BurnKernel.KeepAlive(0, ref q, 60, 120, 1099, 1000, 100) == RM_ReseedDecision.Retry, "KeepAlive: a retry window of exactly retryTicks has elapsed"); }
                {
                    var tk = new List<int> { 0 }; var cl = new List<int> { 1 };
                    Check(RM_BurnKernel.RecordHistory(tk, cl, 2500, 2, 2500, 600000) && !RM_BurnKernel.RecordHistory(tk, cl, 4999, 3, 2500, 600000) && tk.Count == 2, "RecordHistory: a gap of exactly the interval adds a sample, one tick less does not");
                    Check(RM_BurnKernel.HistoryIndexAgo(tk, 3000, 500) == 1 && RM_BurnKernel.HistoryIndexAgo(tk, 3000, 501) == 0, "HistoryIndexAgo: a sample exactly ticksAgo old counts");
                    {   // BURN_HISTORY_FIX_ANCHOR_NEVER_AGES: a history read long after the last fire answers nothing, not an ancient anchor
                        var at = new List<int> { 1000, 3500, 6000 };
                        var ac = new List<int> { 1, 2, 3 };
                        int later = 6000 + 600000 + 1;
                        Check(RM_BurnKernel.PruneHistory(at, ac, later, 600000) == 3 && at.Count == 0 && ac.Count == 0
                              && RM_BurnKernel.HistoryIndexAgo(at, later, 120000) == -1, "an aged-out burn history still answers an anchor");
                        var bt = new List<int> { 1000, 3500 };
                        var bc = new List<int> { 1, 2 };
                        Check(RM_BurnKernel.PruneHistory(bt, bc, 3500 + 600000, 600000) == 1 && bt.Count == 1 && bc[0] == 2, "prune dropped a sample inside the horizon");
                    }
                    ProbeHistorySweep();
                }
                {
                    int rest = 0;
                    RM_FurnaceKernel.RestStep(ref rest, false, 2500, 2500);
                    Check(RM_FurnaceKernel.RestStep(ref rest, true, 30, 2500) == RM_RestOutcome.WokeRested, "RestStep: a rest of exactly the minimum counts");
                    rest = 0; RM_FurnaceKernel.RestStep(ref rest, false, 2499, 2500);
                    Check(RM_FurnaceKernel.RestStep(ref rest, true, 30, 2500) == RM_RestOutcome.WokeTooShort, "RestStep: one tick under the minimum is too short");
                    int g = T.I("FurnaceSleepIgnitionGraceTicks");
                    Check(RM_FurnaceKernel.SleepIgnitionDue(false, g, true, g) && !RM_FurnaceKernel.SleepIgnitionDue(false, g - 1, true, g)
                          && !RM_FurnaceKernel.SleepIgnitionDue(true, g, true, g), "SleepIgnitionDue: due at exactly the grace, not a tick before, never awake");
                    Check(T.I("FurnaceSleepIgnitionGraceTicks") + T.I("FurnaceSleepIgnitionMtbTicks") <= 2 * 2500
                          && T.I("FurnaceSleepIgnitionGraceTicks") + T.I("FurnaceSleepIgnitionMtbTicks") >= 2500, "sleep ignition mean is not 1-2 h of sleep (owner card 2026-11-08 01:01)");
                    Check(FurnaceWarmthMath.RoomHeatCeiling(24f, 50f, 25f) == 75f && FurnaceWarmthMath.RoomHeatCeiling(24f, -30f, 25f) == 24f, "RoomHeatCeiling corners");
                }
                Check(RM_FireEcoKernel.IsScorchableGround("Gravel") && RM_FireEcoKernel.IsScorchableGround("Soil") && RM_FireEcoKernel.IsScorchableGround("Sand") && RM_FireEcoKernel.IsScorchableGround("RM_FE_Ground_Gravel"), "scorchable ground names");
                int ts = 0;
                Check(RM_BurnKernel.KeepAlive(0, ref ts, 60, 120, 1000, 0, 100) == RM_ReseedDecision.Quiet && ts == 60 && RM_BurnKernel.KeepAlive(0, ref ts, 60, 120, 1000, 0, 100) == RM_ReseedDecision.Reseed && RM_BurnKernel.KeepAlive(0, ref ts, 60, 120, 1050, 1000, 100) == RM_ReseedDecision.Retry, "KeepAlive corners");
                Check(RM_BurnKernel.KeepAlive(3, ref ts, 60, 120, 1000, 0, 100) == RM_ReseedDecision.FiresPresent && ts == 0, "a fire resets the quiet clock");
                Check(!RM_BurnKernel.Centroid(0, 0, 0, out _, out _) && RM_BurnKernel.Centroid(7, 9, 2, out int cx, out int cz) && cx == 3 && cz == 4, "Centroid truncates");
                Check(RM_BurnKernel.MeasureDue(60, 0, 60) && !RM_BurnKernel.MeasureDue(60, 1, 60) && RM_BurnKernel.MeasureDue(59, 1, 60), "MeasureDue offset by map id");
                int nf = 5;
                Check(RM_BurnKernel.FrontTick(ref nf, 10, false, () => 99) == RM_FrontAction.Disabled && nf == -1 && RM_BurnKernel.FrontTick(ref nf, 10, true, () => 99) == RM_FrontAction.Armed && nf == 109 && RM_BurnKernel.FrontTick(ref nf, 108, true, () => 99) == RM_FrontAction.Wait && RM_BurnKernel.FrontTick(ref nf, 109, true, () => 50) == RM_FrontAction.Fire && nf == 159, "FrontTick table");
                // PYRE_OPENING_FRONT: every (done, enabled, age) corner of the opening front, and the shipped window is a fresh-map one
                Check(RM_BurnKernel.OpeningFront(true, true, 0, 2500) == RM_OpeningAction.Done && RM_BurnKernel.OpeningFront(true, false, 99999, 2500) == RM_OpeningAction.Done, "OpeningFront: done stays done");
                Check(RM_BurnKernel.OpeningFront(false, true, 0, 2500) == RM_OpeningAction.Light && RM_BurnKernel.OpeningFront(false, true, 2500, 2500) == RM_OpeningAction.Light, "OpeningFront: a fresh map (age 0 .. the window) lights");
                Check(RM_BurnKernel.OpeningFront(false, true, 2501, 2500) == RM_OpeningAction.Skip, "OpeningFront: a map past the window is not fresh (an old map that gains the component must not burst into flame)");
                Check(RM_BurnKernel.OpeningFront(false, false, 0, 2500) == RM_OpeningAction.Skip, "OpeningFront: the fire clock off drops it (all-off degrades to no fire)");
                Check(T.I("OpeningFrontWidthCells") >= 1 && T.I("OpeningFrontWidthCells") < T.I("FireFrontWidthCells") && T.F("OpeningFrontFireSize") > T.F("SmoulderFireSize") && T.I("OpeningFrontWindowTicks") > 0 && T.I("OpeningFrontWindowTicks") <= 60000, "OpeningFront tuning: a small line (under a scheduled front), a fire that can walk (over the dying reseed smoulder), a window inside the first day");
                {
                    // the opening front lights at most once: replay a map's watch intervals with random enabled / took outcomes
                    var orng = new Random(7);
                    for (int map = 0; map < 200; map++)
                    {
                        bool done = false; int took = 0;
                        for (int age = 0; age <= 6000; age += 60)
                        {
                            var a = RM_BurnKernel.OpeningFront(done, orng.Next(8) != 0, age, 2500);
                            if (a == RM_OpeningAction.Skip) done = true;
                            else if (a == RM_OpeningAction.Light && orng.Next(3) == 0) { done = true; took++; }
                            Check(a != RM_OpeningAction.Light || age <= 2500, "OpeningFront lit past the window at age " + age);
                        }
                        Check(done && took <= 1, "OpeningFront did not settle, or took more than once, on map " + map);
                    }
                }
                {
                    // Yesterday's fire (PyrelandsYesterdayFire, 2026-11-07): the scar's shape, ages, arc and site rules
                    float rag = T.F("YesterdayFireRagged"), clr = T.F("YesterdayFireFrontClearance"), floor = T.F("YesterdayFireFloorRadius");
                    float rMin = T.F("YesterdayFireMinRadius"), rMax = T.F("YesterdayFireMaxRadius");
                    Check(Math.Abs(RM_BurnKernel.ScarRadius(50f, 125f, 70f, 0.22f, 20f) - 55f / 1.22f) < 1e-3f && RM_BurnKernel.ScarRadius(40f, 125f, 70f, 0.22f, 20f) == 40f
                        && RM_BurnKernel.ScarRadius(50f, 75f, 70f, 0.22f, 20f) == 0f && RM_BurnKernel.ScarRadius(50f, 10f, 70f, 0.22f, 20f) == 0f, "ScarRadius: a 250 map's edge middle shrinks a 50 to 45, a 150 map gets none");
                    var yr = new Random(11);
                    for (int i = 0; i < 2000; i++)
                    {
                        float rolled = rMin + (float)yr.NextDouble() * (rMax - rMin), clearance = (float)yr.NextDouble() * 300f;
                        float r = RM_BurnKernel.ScarRadius(rolled, clearance, clr, rag, floor);
                        Check(r == 0f || (r >= floor && r <= rolled && r * (1f + rag) <= clearance - clr + 1e-3f), "ScarRadius: reach past the clearance, or over the roll, at " + rolled + "/" + clearance);
                        float noise = (float)(yr.NextDouble() * 6 - 3), b = RM_BurnKernel.ScarBoundary(rolled, noise, rag);
                        Check(b >= rolled * (1f - rag) - 1e-3f && b <= rolled * (1f + rag) + 1e-3f, "ScarBoundary outside radius +- ragged at noise " + noise);
                        float dx = (float)(yr.NextDouble() * 2 - 1), dz = (float)yr.NextDouble();
                        float bear = RM_BurnKernel.ScarBearing(dx, dz, 0f, 1f), cos = (float)Math.Cos(bear);
                        Check(Math.Abs(bear) <= Math.PI / 2 + 1e-4, "ScarBearing: a cell on the map side reads past +-pi/2");
                        Check(Math.Abs(cos - 0.5f) < 1e-3f || RM_BurnKernel.ArcFacing(dx, dz, 0f, 1f, 0.5f) == (cos >= 0.5f) || dx * dx + dz * dz < 1e-10f, "ArcFacing disagrees with ScarBearing's cone at " + dx + "," + dz);
                    }
                    Check(RM_BurnKernel.ScarBoundary(40f, 0f, 0.22f) == 40f, "ScarBoundary: no noise is the radius");
                    Check(RM_BurnKernel.ScarStampTick(100000, 0f, 45000, 1250) == 55000 && RM_BurnKernel.ScarStampTick(100000, 1f, 45000, 1250) == 98750
                        && RM_BurnKernel.ScarStampTick(100000, -5f, 45000, 1250) == 55000 && RM_BurnKernel.ScarStampTick(100000, 7f, 45000, 1250) == 98750
                        && RM_BurnKernel.ScarStampTick(0, 0.5f, 45000, 1250) == 0, "ScarStampTick: oldest at the edge, youngest at the front, clamped in depth and at tick 0");
                    int lastStamp = int.MinValue;
                    for (int i = 0; i <= 100; i++)
                    {
                        int st = RM_BurnKernel.ScarStampTick(30000, i / 100f, 45000, 1250);
                        Check(st >= lastStamp && st >= 0, "ScarStampTick not monotone (or negative) at depth " + i / 100f);
                        lastStamp = st;
                    }
                    double r59 = 59 * Math.PI / 180, r61 = 61 * Math.PI / 180;
                    Check(RM_BurnKernel.ArcFacing(0f, 5f, 0f, 1f, 0.5f) && RM_BurnKernel.ArcFacing((float)Math.Sin(r59), (float)Math.Cos(r59), 0f, 1f, 0.5f)
                        && !RM_BurnKernel.ArcFacing((float)Math.Sin(r61), (float)Math.Cos(r61), 0f, 1f, 0.5f) && !RM_BurnKernel.ArcFacing(1f, 0f, 0f, 1f, 0.5f)
                        && !RM_BurnKernel.ArcFacing(0f, 0f, 0f, 1f, 0.5f) && !RM_BurnKernel.ArcFacing(0f, -1f, 0f, 1f, 0.5f), "ArcFacing: straight in and 59 deg are arc; 61, 90, behind and the centre are not");
                    Check(RM_BurnKernel.ArcStride(10, 32, 2) == 2 && RM_BurnKernel.ArcStride(94, 32, 2) == 3 && RM_BurnKernel.ArcStride(5, 32, 0) == 1, "ArcStride table");
                    for (int n = 0; n <= 2000; n++)
                    {
                        int s = RM_BurnKernel.ArcStride(n, 32, 2), fires = 0;
                        for (int i = s / 2; i < n; i += s) fires++;
                        Check(s >= 2 && fires <= 32 && (n < 2 || fires >= 1), "ArcStride: " + fires + " fires at stride " + s + " on " + n + " arc cells");
                    }
                    Check(!RM_BurnKernel.ScarSiteUsable(0, 0, 0.6f) && !RM_BurnKernel.ScarSiteUsable(38, 64, 0.6f) && RM_BurnKernel.ScarSiteUsable(39, 64, 0.6f)
                        && RM_BurnKernel.ScarSiteUsable(64, 64, 1f), "ScarSiteUsable: 38.4 of 64 is the 0.6 line");
                    int[][] sizes = { new[] { 250, 250 }, new[] { 200, 275 } };
                    foreach (int[] sz in sizes)
                    {
                        for (int e = 0; e < 5; e++)
                        {
                            foreach (float along in new[] { 0f, 0.3f, 0.5f, 1f, 1.5f })
                            {
                                RM_BurnKernel.ScarEdgeFrame(e, along, sz[0], sz[1], out int ex, out int ez, out int enx, out int enz);
                                bool inb = ex >= 0 && ex < sz[0] && ez >= 0 && ez < sz[1];
                                int ix = ex + enx, iz = ez + enz, ox = ex - enx, oz = ez - enz;
                                Check(inb && Math.Abs(enx) + Math.Abs(enz) == 1 && ix >= 0 && ix < sz[0] && iz >= 0 && iz < sz[1]
                                    && !(ox >= 0 && ox < sz[0] && oz >= 0 && oz < sz[1]), "ScarEdgeFrame: edge " + e + " along " + along + " not on the edge with an inward normal");
                            }
                        }
                    }
                    RM_BurnKernel.ScarEdgeFrame(0, 0.5f, 250, 250, out int nxc, out int nzc, out int nnx, out int nnz);
                    Check(nzc == 249 && nnz == -1 && nnx == 0 && (nxc == 124 || nxc == 125), "ScarEdgeFrame: 0 is north (top row, normal south), mid-edge");
                    Check(Math.Abs(RM_BurnKernel.ScarBearing(0f, 3f, 0f, 1f)) < 1e-6f && Math.Abs(RM_BurnKernel.ScarBearing(1f, 0f, 0f, 1f) + Math.PI / 2) < 1e-5
                        && Math.Abs(RM_BurnKernel.ScarBearing(-1f, 0f, 0f, 1f) - Math.PI / 2) < 1e-5, "ScarBearing: 0 straight in, -+pi/2 along the edge");
                    Check(Math.Abs(RM_BurnKernel.ScarSproutChance(0f, 0.15f, 0.6f) - 0.15f) < 1e-6f && Math.Abs(RM_BurnKernel.ScarSproutChance(0.3f, 0.15f, 0.6f) - 0.075f) < 1e-6f
                        && RM_BurnKernel.ScarSproutChance(0.6f, 0.15f, 0.6f) == 0f && RM_BurnKernel.ScarSproutChance(0.9f, 0.15f, 0.6f) == 0f
                        && Math.Abs(RM_BurnKernel.ScarSproutChance(-1f, 0.15f, 0.6f) - 0.15f) < 1e-6f && RM_BurnKernel.ScarSproutChance(0.1f, 0.15f, 0f) == 0f, "ScarSproutChance table");
                    float lastSprout = float.MaxValue;
                    for (int i = 0; i <= 100; i++)
                    {
                        float ch = RM_BurnKernel.ScarSproutChance(i / 100f, 0.15f, 0.6f);
                        Check(ch <= lastSprout && ch >= 0f, "ScarSproutChance rises with depth at " + i / 100f);
                        lastSprout = ch;
                    }
                    Check(rMin > floor && rMin <= rMax && clr >= 70f && rag > 0f && rag < 0.5f
                        && RM_BurnKernel.ScarRadius(rMax, 125f, clr, rag, floor) >= rMin && RM_BurnKernel.ScarRadius(rMax, 75f, clr, rag, floor) == 0f
                        && T.F("YesterdayFireSiteMinAlong") * 249f >= rMax * (1f + rag) && T.F("YesterdayFireSiteMinAlong") < T.F("YesterdayFireSiteMaxAlong")
                        && T.F("YesterdayFireSiteMaxAlong") < 1f && T.I("YesterdayFireSiteSamples") >= 16 && T.F("YesterdayFireSiteMinBurnable") > 0f && T.F("YesterdayFireSiteMinBurnable") <= 1f
                        && T.I("YesterdayFireOldestAgeTicks") > T.I("YesterdayFireYoungestAgeTicks") && T.I("YesterdayFireYoungestAgeTicks") > 0 && T.I("YesterdayFireOldestAgeTicks") <= 120000
                        && T.F("YesterdayFireArcMinCos") > 0f && T.F("YesterdayFireArcMinCos") < 1f && T.I("YesterdayFireArcStride") >= 1 && T.I("YesterdayFireArcFireCap") >= 1
                        && T.I("YesterdayFirePods") >= 1 && T.F("YesterdayFireYoungDepth") > T.F("YesterdayFireSproutEndDepth") && T.F("YesterdayFireYoungDepth") < 1f
                        && T.F("YesterdayFireSproutChance") > 0f && T.F("YesterdayFireSproutChance") < 0.5f && T.F("YesterdayFireSproutGrowthMin") > 0f
                        && T.F("YesterdayFireSproutGrowthMin") < T.F("YesterdayFireSproutGrowthMax") && T.F("YesterdayFireSproutGrowthMax") <= 1f && T.F("YesterdayFireWetReach") > 0f,
                        "YesterdayFire tuning: a 250 map's edge middle gets a full scar and a 150 map none, the scar clears the corners, ages run edge to front, pods past the sprouts");
                }
                Check(RM_BurnKernel.ScheduleTicks(2f, 4f, 0f, 60000) == 120000 && RM_BurnKernel.ScheduleTicks(2f, 4f, 1f, 60000) == 240000, "ScheduleTicks ends");
            }
            catch (Exception e) { fails.Add("units: " + e.Message); }
            return fails;
        }

        public static bool Run(double scale, int? oneSeed, string only, string tuningPath)
        {
            var sw = Stopwatch.StartNew();
            bool ok = true;
            try
            {
                if (tuningPath == null) throw new Exception("--tuning <path to PyrelandsTuning.cs> was not given");
                T = Tun.Load(tuningPath);
            }
            catch (Exception e) { Console.WriteLine("FAIL cannot read the tuning constants (a fuzz that cannot read them is blind): " + e.Message); return false; }
            int N(int n) { return oneSeed.HasValue ? 1 : (int)(n * scale); }
            int S(int baseSeed) { return oneSeed ?? baseSeed; }
            var fam = new (string name, Func<List<string>> run)[]
            {
                ("burn", () => Burn(N(1200), S(1))),
                ("furnace", () => Furnace(N(800), S(1))),
                ("eco", () => Eco(N(4000), S(1))),
                ("hawk", () => Hawk(N(300), S(1), !oneSeed.HasValue && scale >= 1)),
                ("rewards", () => FireHawkRewardsFuzz.Run(N(2000), S(1))),
                ("wither", () => RoofWitherFuzz.Run(N(3000), S(1))),
                ("units", () => Units()),
                ("ashscenario", () => AshScenario()),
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
            Console.WriteLine($"burn: measures {Measures}, debt rises {DebtRises} / decays {DebtDecays}, reseed attempts {ReseedAttempts} (landed {ReseedSuccess}), fronts armed {FrontsArmed} / fired {FrontsFired}, history samples {HistorySamples} (longest ring {HistoryMaxLen}), raids fired {RaidsFired} / insults {RaidInsults} / refused {RaidRefused} / gated off {RaidGated}, arson-liveness probes {LivenessChecks}, harvests allowed {HarvestsAllowed} / refused {HarvestsRefused}");
            Console.WriteLine($"burn front line: the old truncated construction lit {LegacyWidths - LegacyCellsLost} of {LegacyWidths} requested cells ({100.0 * (LegacyWidths - LegacyCellsLost) / Math.Max(1, LegacyWidths):F1}%); the kernel line is exact");
            Console.WriteLine($"furnace: charge ups {ChargeUps} / downs {ChargeDowns} / holds {ChargeHolds}, rests rolled {RestsRolled} / too short {RestsShort}, small beasts with zero bed cells {BedZeroCells}; empty-to-full at 40 C = {ChargeDaysAt40:F1} days, at 60 C = {ChargeDaysAt60:F1} days");
            Console.WriteLine($"eco: mixed patches supplied {MixedSupplied}; scores in band {ScoresInBand} / outside {ScoresOutside} / off {ScoresOff}, zero-rate skips {AshSkips}, ash attempts {AshAttemptsTotal}, once-hits {OnceHits}, set clears {OnceClears}");
            Console.WriteLine($"smoke: {SmokeCases} cases ({SmokeChoking} choked, {SmokeClear} spared), worst |gain - formula| {SmokeWorstErr:G3} (limit 1e-6); 'choking' outdoors at tick {SmokeChokingAt} (limit 10000, the smoke's shortest spell); roofed worst severity {SmokeRoofWorst:G3} (limit 0)");
            if (!oneSeed.HasValue && scale >= 1 && only == null)
            {
                var blind = new List<string>();
                if (Measures == 0 || DebtRises == 0 || DebtDecays == 0 || ReseedAttempts == 0 || ReseedSuccess == 0 || FrontsFired == 0 || FrontsArmed == 0 || HistorySamples == 0 || RaidsFired == 0 || RaidInsults == 0 || RaidGated == 0 || LivenessChecks == 0 || HarvestsAllowed == 0 || HarvestsRefused == 0) blind.Add("burn never measured/accrued/decayed/reseeded/fired a front/recorded history/raided/insulted/gated/proved liveness/allowed or refused a harvest");
                if (ChargeUps == 0 || ChargeDowns == 0 || ChargeHolds == 0 || RestsRolled == 0 || RestsShort == 0) blind.Add("furnace never charged/bled/held/rolled a rest/skipped a short rest");
                if (SmokeCases == 0 || SmokeChoking == 0 || SmokeClear == 0 || SmokeChokingAt < 0) blind.Add("smoke never choked, never spared, or never ran its clock");
                if (ScoresInBand == 0 || ScoresOutside == 0 || ScoresOff == 0 || AshSkips == 0 || AshAttemptsTotal == 0 || OnceClears == 0) blind.Add("eco never scored in/out of band/off, skipped a zero rate, deposited ash, or cleared its roll set");
                foreach (var b in blind) { Console.WriteLine("FAIL fuzz is blind: " + b); ok = false; }
            }
            Console.WriteLine($"pyrelands fuzz: {Cases} cases, {Steps} steps, {sw.Elapsed.TotalSeconds:F2}s total -> {(ok ? "OK" : "FAILED")}");
            return ok;
        }
    }
}
