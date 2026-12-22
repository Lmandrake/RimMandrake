// Approach B for the Miasma: seeded random ACTION SEQUENCES over the Verse-free kernel the mod calls (RM_MiasmaKernel.cs):
//   creche  - the warden mother's young ledger: registration, betrayal, returns, the one-shot succession
//   rot     - the rotting bed's clock, bones and stacks
//   flotsam - the yard's seed / restock cadence, request sizing and table pick
//   pick    - the three nearest-thing pickers against a brute-force reference
//   units   - tables, boundaries, the biome score, the attar balm
// The model (reference sets, double-precision oracles) is this file's own; every number under test comes from the production kernel.
// A failing sequence is shrunk by delta debugging and printed as `family seed N: message | actions`, so it replays exactly.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Linq;

namespace RimMandrake.Miasma.Fuzz
{
    internal static class MiasmaFuzz
    {
        public static long Cases, Steps;
        private static readonly List<string> Info = new List<string>();
        private static readonly Dictionary<string, long> Stats = new Dictionary<string, long>();
        private static void Hit(string k) { Stats[k] = (Stats.TryGetValue(k, out long v) ? v : 0) + 1; }

        internal struct Act
        {
            public int kind, a, b, c;
            public string Name;
            public override string ToString() { return Name + "(" + a + "," + b + "," + c + ")"; }
        }

        private static void Check(bool ok, string msg) { if (!ok) throw new Exception(msg); }
        private static string F(double v) { return v.ToString("R", CultureInfo.InvariantCulture); }
        private const float Eps = 1e-4f;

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

        private static List<string> RunFamily<W>(string name, int n, int baseSeed, int mult, string[] names, int[] kindWeights, int maxLen,
            Func<int, W> make, Action<W, Act> step, int aMax, int bMax, int cMax)
        {
            var fails = new List<string>();
            int total = kindWeights.Sum();
            Func<int, List<Act>, string> run = (seed, acts) =>
            {
                try { var w = make(seed); foreach (var a in acts) { step(w, a); Steps++; } return null; }
                catch (Exception ex) { return ex.Message; }
            };
            for (int k = 0; k < n; k++)
            {
                int seed = baseSeed + k;
                var r = new Random(seed * mult + 3);
                int len = r.Next(5, maxLen);
                var acts = new List<Act>(len);
                for (int i = 0; i < len; i++)
                {
                    int pick = r.Next(total), kind = 0;
                    while (pick >= kindWeights[kind]) { pick -= kindWeights[kind]; kind++; }
                    acts.Add(new Act { kind = kind, Name = names[kind], a = r.Next(aMax), b = r.Next(bMax), c = r.Next(cMax) });
                }
                Cases++;
                if (run(seed, acts) == null) continue;
                var min = Shrink(acts, t => run(seed, t) != null);
                fails.Add(name + " seed " + seed + ": " + run(seed, min) + " | " + string.Join(" ", min));
                if (fails.Count >= 5) break;
            }
            return fails;
        }

        // ===================================================================== creche: the young ledger

        private sealed class Young { public int id; public bool dead, destroyed, player; public override string ToString() { return "y" + id; } }

        private sealed class CrecheWorld
        {
            public RM_MiasmaKernel.CrecheLedger<Young> ledger = new RM_MiasmaKernel.CrecheLedger<Young>();
            public List<Young> all = new List<Young>();
            public List<Young> registered = new List<Young>();     // reference: registration order
            public bool motherCached = true, motherDead, motherDestroyed, setting = true;
            public int promotions, nextId = 1, returned, nulls;
        }

        private static bool Eligible(Young y) { return !y.dead && !y.destroyed && y.player; }
        private static bool Owed(Young y) { return !y.dead && !y.destroyed && !y.player; }

        private static void CrecheStep(CrecheWorld w, Act a)
        {
            Young pick = w.all.Count == 0 ? null : w.all[a.a % w.all.Count];
            var L = w.ledger;
            bool doneBefore = L.successionDone, betrayedBefore = L.betrayed;
            var heirBefore = L.heir;
            switch (a.kind)
            {
                case 0: // a stranded young appears (registered once; a second registration is ignored)
                {
                    var y = new Young { id = w.nextId++ };
                    w.all.Add(y);
                    L.Register(y); w.registered.Add(y);
                    L.Register(y);
                    L.Register(null);
                    Check(L.young.Count(x => x == y) == 1, "a young was registered twice");
                    Check(L.young.Count(x => x == null) <= w.nulls, "Register(null) added a null");
                    break;
                }
                case 1: if (pick != null) pick.player = true; break;                         // it is tamed by hand
                case 2: if (pick != null) pick.dead = true; break;
                case 3: if (pick != null) pick.destroyed = true; break;
                case 4: L.Betray(); Hit("creche.betray"); break;
                case 5: // carried back to its mother (the caller refuses when the mother is betrayed)
                {
                    if (pick == null || RM_MiasmaKernel.ReturnRefused(L.betrayed)) break;
                    int before = L.returnedCount;
                    pick.player = false;
                    L.NoteReturned(pick);
                    w.registered.Remove(pick);
                    Check(L.returnedCount == before + 1 && !L.young.Contains(pick), "a returned young stayed owed");
                    Hit("creche.returned");
                    break;
                }
                case 6: w.motherDead = true; if ((a.b & 1) == 0) w.motherDestroyed = true; break;
                case 7: // the comp's poll
                {
                    if (!L.PollDue(w.setting)) break;
                    if (RM_MiasmaKernel.MotherNeedsLookup(w.motherCached, w.motherDead, w.motherDestroyed))
                        w.motherCached = !w.motherDead;
                    if (!w.motherCached || !w.motherDead)
                    {
                        Check(!w.motherDead, "dead mother was dropped from cache before succession (corpse destroyed=" + w.motherDestroyed + ")");
                        break;
                    }
                    Young want = w.registered.FirstOrDefault(Eligible);
                    Young got = L.TryPromote(Eligible);
                    Check(got == want, "promoted " + got + ", the first eligible young in registration order is " + want);
                    Check(L.successionDone, "an attempt did not spend the creche's one succession");
                    if (got != null) { w.promotions++; Check(L.heir == got, "heir not recorded"); Hit("creche.heir"); } else Hit("creche.noheir");
                    break;
                }
                case 8: w.setting = !w.setting; break;
                case 9: // save + load: Scribe copies the list by reference and the fields by value
                {
                    var n = new RM_MiasmaKernel.CrecheLedger<Young>();
                    n.young = new List<Young>(L.young);
                    // Scribe_Collections (reference mode) hands back a null for a young that was destroyed while off the map
                    for (int i = 0; i < n.young.Count; i++)
                        if (n.young[i] != null && n.young[i].destroyed && (a.b & 1) == 0) { w.registered.Remove(n.young[i]); n.young[i] = null; w.nulls++; Hit("creche.nulled"); }
                    n.heir = L.heir; n.successionDone = L.successionDone; n.betrayed = L.betrayed; n.returnedCount = L.returnedCount;
                    w.ledger = n;
                    break;
                }
            }
            L = w.ledger;
            // ---- invariants
            Check(L.young.Where(y => y != null).Distinct().Count() == L.young.Count(y => y != null) && L.young.Count(y => y == null) <= w.nulls, "the young list holds a duplicate or an unexplained null");
            Check(L.young.Where(y => y != null).SequenceEqual(w.registered), "the young list drifted from the registration order");
            if (doneBefore) Check(L.successionDone, "a spent succession came back");
            if (betrayedBefore) Check(L.betrayed && L.successionDone && L.heir == null, "a betrayal was undone or left an heir");
            if (L.betrayed) Check(L.successionDone && L.heir == null, "a betrayed creche is not void");
            if (L.heir != null) { Check(L.successionDone && !L.betrayed, "an heir without a spent succession, or in a betrayed creche"); Check(L.young.Contains(L.heir) || w.ledger.heir == heirBefore, "the heir is not one of the young"); }
            Check(L.YoungOwed(Owed) == w.registered.Count(Owed), "owed " + L.YoungOwed(Owed) + " != reference " + w.registered.Count(Owed));
            Check(w.promotions <= 1, "the creche promoted " + w.promotions + " heirs (one attempt, ever)");
            Check(L.PollDue(w.setting) == (!L.successionDone && w.setting), "PollDue disagrees with its definition");
            if (L.successionDone) Check(!L.PollDue(true), "a spent creche is still polled");
        }

        // ===================================================================== rot: the rotting bed

        private sealed class RotWorld
        {
            public List<int> stored = new List<int>();     // corpse ids in the bed, in slot order
            public int target = -1, rotTicks, rotting = -1;   // rotting = corpse id; target is the kernel's "is something being rotted" flag
            public float days = 3f;
            public int nextId = 1;
            public int rotDone;
            public Dictionary<int, int> presentTicks = new Dictionary<int, int>();   // reference: consecutive rare ticks as the rotting corpse
            public int refRotting = -1, refTicks;
        }

        private static void RotTick(RotWorld w)
        {
            int rotDown = RM_MiasmaKernel.RotDownTicks(w.days, 60000);
            bool valid = w.rotting >= 0 && w.stored.Contains(w.rotting);
            int candidate = valid ? -1 : (w.stored.Count > 0 ? w.stored[0] : -1);
            int targetFlag = w.rotting >= 0 ? 0 : -1;
            int ticksBefore = w.rotTicks;
            RM_MiasmaKernel.RotStep(ref targetFlag, ref w.rotTicks, valid, candidate, rotDown, out bool done);
            if (!valid) w.rotting = candidate;
            // reference clock
            if (!valid) { w.refRotting = candidate; w.refTicks = 0; }
            if (w.refRotting >= 0)
            {
                w.refTicks += 250;
                bool fin = w.refTicks >= rotDown;
                Check(done == fin, "rot done=" + done + " at " + w.refTicks + "/" + rotDown + " ticks");
                if (fin) { w.stored.Remove(w.refRotting); w.refRotting = -1; w.refTicks = 0; w.rotting = -1; w.rotDone++; Hit("rot.done"); }
                else Check(w.rotTicks == w.refTicks, "rot clock " + w.rotTicks + " != reference " + w.refTicks);
            }
            else Check(!done && w.rotTicks == 0, "a rot tick with nothing stored advanced the clock");
            if (done) Check(w.rotTicks == 0, "a finished rot left its clock running");
            Check(w.rotTicks <= rotDown, "rot clock " + w.rotTicks + " ran past the rot-down length " + rotDown);
        }

        private static void RotStepFn(RotWorld w, Act a)
        {
            switch (a.kind)
            {
                case 0: w.stored.Add(w.nextId++); break;
                case 1: if (w.stored.Count > 0) w.stored.RemoveAt(a.a % w.stored.Count); break;           // stolen, hauled out, or decayed
                case 2: for (int i = 0, n = 1 + a.a % 30; i < n; i++) RotTick(w); break;
                case 3: w.days = new[] { 0.5f, 1f, 3f, 10f, 0.001f }[a.a % 5]; break;
            }
        }

        // ===================================================================== flotsam

        private static readonly float[] FlotsamWeights = { 4f, 4f, 3f, 1f };

        private sealed class FlotsamWorld
        {
            public bool seeded; public int last = -1, recede = -1, placed;
            public int seeds, restocks;
            public float amount = 1f;
        }

        private static void FlotsamStepFn(FlotsamWorld w, Act a)
        {
            switch (a.kind)
            {
                case 0: // the yard's 250 tick look
                {
                    bool seededBefore = w.seeded; int lastBefore = w.last;
                    int stacks = RM_MiasmaKernel.FlotsamStep(ref w.seeded, ref w.last, w.recede);
                    if (!seededBefore) { Check(stacks == 24 && w.seeded && w.last == w.recede, "first look must seed 24 and record the recede tick"); w.seeds++; Hit("flotsam.seed"); }
                    else if (w.recede > lastBefore) { Check(stacks == 14 && w.last == w.recede, "a recede must restock 14"); w.restocks++; Hit("flotsam.restock"); }
                    else Check(stacks == 0 && w.last == lastBefore, "no new recede and still " + stacks + " stacks");
                    Check(w.seeds <= 1, "the yard seeded twice");
                    if (stacks > 0)
                    {
                        int want = RM_MiasmaKernel.FlotsamWant(stacks, w.amount, w.placed);
                        int cap = (int)Math.Round(70 * w.amount), req = (int)Math.Round(stacks * w.amount);
                        Check(want == Math.Min(req, cap - w.placed), "want " + want + " != min(request " + req + ", room " + (cap - w.placed) + ")");
                        if (want > 0) { Check(w.placed + want <= cap, "the yard would pass its cap"); w.placed += want; }
                    }
                    break;
                }
                case 1: w.recede = Math.Max(w.recede, 1000 * (1 + a.a % 50)) + (a.b % 3 == 0 ? 0 : 500); break;       // a recede completes (tick moves forward)
                case 2: w.recede = -1; break;                                                                         // no gradient axis component
                case 3: w.amount = new[] { 0.25f, 0.5f, 1f, 2f, 3f }[a.a % 5]; break;
                case 4: w.placed = Math.Max(0, w.placed - (a.a % 30)); break;                                         // goods get hauled away
            }
        }

        // ===================================================================== pick: the nearest-thing pickers

        private static void PickStep(object _, Act a)
        {
            var r = new Random(a.a * 1000 + a.b);
            int n = r.Next(0, 9);
            var d = new List<float>();
            for (int i = 0; i < n; i++) d.Add(r.Next(0, 6) * 4f + (r.Next(5) == 0 ? 1f : 0f));    // many exact ties
            float max = new[] { 0f, 4f, 9f, 16f, 20f, 100f }[a.c % 6];
            // reference: indices within bound, then first/last of the minimum
            Func<bool, int> firstMin = inclusive =>
            {
                var cand = Enumerable.Range(0, n).Where(i => inclusive ? d[i] <= max : d[i] < max).ToList();
                if (cand.Count == 0) return -1;
                float m = cand.Min(i => d[i]);
                return cand.First(i => d[i] == m);
            };
            var inc = Enumerable.Range(0, n).Where(i => d[i] <= max).ToList();
            int lastMin = inc.Count == 0 ? -1 : inc.Last(i => d[i] == inc.Min(j => d[j]));
            Check(RM_MiasmaKernel.NearestFirstInclusive(d, max) == firstMin(true), "NearestFirstInclusive " + RM_MiasmaKernel.NearestFirstInclusive(d, max) + " vs " + firstMin(true) + " for [" + string.Join(",", d) + "] max " + max);
            Check(RM_MiasmaKernel.NearestFirstStrict(d, max) == firstMin(false), "NearestFirstStrict " + RM_MiasmaKernel.NearestFirstStrict(d, max) + " vs " + firstMin(false) + " for [" + string.Join(",", d) + "] max " + max);
            Check(RM_MiasmaKernel.NearestLastInclusive(d, max) == lastMin, "NearestLastInclusive " + RM_MiasmaKernel.NearestLastInclusive(d, max) + " vs " + lastMin + " for [" + string.Join(",", d) + "] max " + max);
            if (n > 1 && d.Distinct().Count() < n) Hit("pick.ties");
            if (d.Any(x => x == max)) Hit("pick.atBound");
        }

        // ===================================================================== units

        public static List<string> Units(int n, int baseSeed)
        {
            var fails = new List<string>();
            Action<string> bad = m => { if (fails.Count < 8) fails.Add("units: " + m); };
            var r = new Random(baseSeed);

            // --- bones and rot length
            Cases++;
            {
                if (RM_MiasmaKernel.RotDownTicks(3f, 60000) != 180000 || RM_MiasmaKernel.RotDownTicks(0.5f, 60000) != 30000 || RM_MiasmaKernel.RotDownTicks(0.001f, 60000) != 2500 || RM_MiasmaKernel.RotDownTicks(0f, 60000) != 2500) bad("rot-down length table");
                if (RM_MiasmaKernel.BonesFor(0f, 8f) != 1 || RM_MiasmaKernel.BonesFor(1f, 8f) != 8 || RM_MiasmaKernel.BonesFor(0.01f, 8f) != 1 || RM_MiasmaKernel.BonesFor(6f, 8f) != 48) bad("bones table");
                float prev = 0;
                for (float s = 0; s < 12; s += 0.05f) { Steps++; int b = RM_MiasmaKernel.BonesFor(s, 8f); if (b < prev || b < 1) bad("bones fell or went under 1 at body size " + s); prev = b; }
                for (int k = 0; k < Math.Max(1, n / 5); k++)
                {
                    Steps++;
                    int total = r.Next(0, 5000), limit = r.Next(1, 200);
                    var st = RM_MiasmaKernel.StackSplit(total, limit);
                    if (st.Sum() != total) bad("stacks " + string.Join("+", st.Take(4)) + "... sum " + st.Sum() + " != " + total);
                    if (st.Any(x => x < 1 || x > limit)) bad("a stack outside 1.." + limit);
                    if (st.Count > 0 && st.Take(st.Count - 1).Any(x => x != limit)) bad("a non-final stack is not full");
                    if (st.Count != (total + limit - 1) / limit) bad("stack count " + st.Count + " for " + total + "/" + limit);
                }
            }

            // --- flotsam pick: proportional, edges
            Cases++;
            {
                var counts = new int[4]; int N = 200000;
                for (int i = 0; i < N; i++) { Steps++; counts[RM_MiasmaKernel.FlotsamPick(FlotsamWeights, (float)r.NextDouble())]++; }
                double[] share = { 4 / 12.0, 4 / 12.0, 3 / 12.0, 1 / 12.0 };
                for (int i = 0; i < 4; i++) if (Math.Abs(counts[i] / (double)N - share[i]) > 0.01) bad("flotsam row " + i + " share " + counts[i] / (double)N + ", want " + share[i]);
                if (RM_MiasmaKernel.FlotsamPick(FlotsamWeights, 0f) != 0) bad("roll 0 should pick the first row");
                if (RM_MiasmaKernel.FlotsamPick(FlotsamWeights, MathF.BitDecrement(1f)) != 3) bad("the top of the range should pick the last row");
                if (RM_MiasmaKernel.FlotsamPick(new float[0], 0.5f) != 0) bad("an empty table must fall back to row 0");
            }

            // --- reach / protocol tables
            Cases++;
            {
                Steps += 8;
                if (RM_MiasmaKernel.ReachOrDefault(null) != 16f || RM_MiasmaKernel.ReachOrDefault(0f) != 16f || RM_MiasmaKernel.ReachOrDefault(-3f) != 16f || RM_MiasmaKernel.ReachOrDefault(22f) != 22f) bad("reach defaults");
                if (!RM_MiasmaKernel.ReturnInReach(true, 16f, 16f) || RM_MiasmaKernel.ReturnInReach(true, 16.01f, 16f) || RM_MiasmaKernel.ReturnInReach(false, 1f, 16f)) bad("return reach boundary");
                if (RM_MiasmaKernel.SaleCounts(false, true) || RM_MiasmaKernel.SaleCounts(true, false) || !RM_MiasmaKernel.SaleCounts(true, true)) bad("sale gate");
                if (!RM_MiasmaKernel.ReturnRefused(true) || RM_MiasmaKernel.ReturnRefused(false)) bad("betrayed mother must refuse");
                if (!RM_MiasmaKernel.MotherNeedsLookup(false, false, false) || RM_MiasmaKernel.MotherNeedsLookup(true, false, false)
                    || !RM_MiasmaKernel.MotherNeedsLookup(true, false, true) || RM_MiasmaKernel.MotherNeedsLookup(true, true, false)
                    || RM_MiasmaKernel.MotherNeedsLookup(true, true, true)) bad("mother lookup gate");
                if (!RM_MiasmaKernel.AttarBillBlocked(false, true) || RM_MiasmaKernel.AttarBillBlocked(true, true)
                    || RM_MiasmaKernel.AttarBillBlocked(false, false) || RM_MiasmaKernel.AttarBillBlocked(true, false)) bad("attar bill gate");
                int q = RM_MiasmaKernel.RefusalQuietTicks;
                if (q < 2500) bad("refusal quiet window shorter than an hour");
                if (!RM_MiasmaKernel.RefusalMaySpeak(false, 0, 0) || RM_MiasmaKernel.RefusalMaySpeak(true, 1000, 1000)
                    || RM_MiasmaKernel.RefusalMaySpeak(true, 1000, 1000 + q - 1) || !RM_MiasmaKernel.RefusalMaySpeak(true, 1000, 1000 + q)
                    || !RM_MiasmaKernel.RefusalMaySpeak(true, 5000, 10)) bad("refusal quiet window");
                // a young parked in her water under a betrayed mother, polled every 250 t for 10 days: one refusal per window
                {
                    bool had = false;
                    int at = 0, spoke = 0;
                    for (int now = 0; now < 600000; now += 250)
                    {
                        Steps++;
                        if (RM_MiasmaKernel.RefusalMaySpeak(had, at, now)) { spoke++; had = true; at = now; }
                    }
                    if (spoke != 600000 / q) bad("refusal spoke " + spoke + " times in 10 days");
                }
            }

            // --- attar balm: a scar of severity s needs ceil((s - 0.01) / 3) applications
            Cases++;
            for (float s = 0.05f; s < 30f; s += 0.37f)
            {
                Steps++;
                float cur = s; int applications = 0; bool removed = false;
                while (!removed && applications < 50) { cur = RM_MiasmaKernel.BalmScar(cur, out removed); applications++; if (cur < 0f) bad("balm took a scar negative"); }
                int want = (int)Math.Ceiling((s - 0.01f) / 3f - 1e-6f); if (want < 1) want = 1;
                if (applications != want) bad("a scar of " + s + " took " + applications + " balms, expected " + want);
            }

            // --- biome score
            Cases++;
            {
                var rg = new RM_MiasmaKernel.BiomeRanges { tempMin = 20f, tempMax = 55f, rainMin = 1000f, rainMax = 4000f, elevMin = 0f, elevMax = 200f, baseScore = 30f, degreeWeight = 0.4f, rainfallDivisor = 300f, riverOrCoastBonus = 12f, spawnChance = 0.04f };
                Func<float, bool> always = g => true, never = g => false;
                Steps += 12;
                if (RM_MiasmaKernel.BiomeScore(true, false, false, true, 1f, 30f, 2000f, 50f, rg, always) != -100f) bad("a null tile scored");
                if (RM_MiasmaKernel.BiomeScore(false, true, false, true, 1f, 30f, 2000f, 50f, rg, always) != -100f) bad("water scored");
                if (RM_MiasmaKernel.BiomeScore(false, false, false, true, 0f, 30f, 2000f, 50f, rg, always) != -100f) bad("rarity 0 scored");
                if (RM_MiasmaKernel.BiomeScore(false, false, true, true, 1f, 30f, 2000f, 50f, rg, always) != 0f) bad("mountains scored");
                if (RM_MiasmaKernel.BiomeScore(false, false, false, false, 1f, 30f, 2000f, 50f, rg, always) != 0f) bad("a tile with no river scored");
                if (RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, 30f, 2000f, 50f, rg, never) != 0f) bad("a failed gate scored");
                if (RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, 19.9f, 2000f, 50f, rg, always) != 0f || RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, 30f, 4000f, 50f, rg, always) != 0f) bad("range edges");
                float want = 30f + (30f - 20f) * 0.4f + (2000f - 1000f) / 300f + 12f;
                if (Math.Abs(RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, 30f, 2000f, 50f, rg, always) - want) > 1e-4f) bad("score arithmetic");
                bool seen = false;
                RM_MiasmaKernel.BiomeScore(false, false, false, true, 30f, 30f, 2000f, 50f, rg, g => { seen = true; return true; });
                if (seen) bad("a gate of 1.2 must not roll");
                for (int k = 0; k < Math.Max(1, n / 50); k++)
                {
                    Steps++;
                    float t = (float)(20 + r.NextDouble() * 35), rain = (float)(1000 + r.NextDouble() * 2999), el = (float)(r.NextDouble() * 200);
                    float s1 = RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, t, rain, el, rg, always);
                    float s2 = RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, Math.Min(55f, t + 2f), rain, el, rg, always);
                    if (s2 < s1 - 1e-4f) bad("the Miasma scores a COLDER tile higher (warmer is better): " + s1 + " -> " + s2);
                    if (s1 < 42f) bad("an eligible tile scored " + s1 + " under base + river bonus");
                }
            }

            // --- tightening found by the mutation proof (each line pins a defect the first fuzz let through)
            Cases++;
            try
            {
                Steps += 40;
                if (RM_MiasmaKernel.RotDownTicks(0.50001f, 60000) != 30001 || RM_MiasmaKernel.RotDownTicks(0.49999f, 60000) != 29999 || RM_MiasmaKernel.RotDownTicks(1f, 2500) != 2500) bad("rot-down length must round to nearest");
                // a finished rot clears its target (the next bed tick must pick a new corpse, not keep rotting the old one)
                {
                    int target = 0, rot = 2500 - 250; bool done;
                    RM_MiasmaKernel.RotStep(ref target, ref rot, true, -1, 2500, out done);
                    if (!done || target != -1 || rot != 0) bad("a finished rot left target " + target + " / clock " + rot);
                }
                // a roll that lands exactly on a cumulative weight belongs to the row it closes
                {
                    var w = new float[] { 1f, 1f, 2f };
                    if (RM_MiasmaKernel.FlotsamPick(w, 0.25f) != 0 || RM_MiasmaKernel.FlotsamPick(w, 0.5f) != 1 || RM_MiasmaKernel.FlotsamPick(w, 0.75f) != 2 || RM_MiasmaKernel.FlotsamPick(w, 0.4999f) != 1) bad("flotsam pick boundary rolls");
                }
                // a zero rainfall divisor must not divide by zero
                {
                    var rg = new RM_MiasmaKernel.BiomeRanges { tempMin = 20f, tempMax = 55f, rainMin = 1000f, rainMax = 4000f, elevMin = 0f, elevMax = 200f, baseScore = 30f, degreeWeight = 0.4f, rainfallDivisor = 0f, riverOrCoastBonus = 12f, spawnChance = 1f };
                    float sc = RM_MiasmaKernel.BiomeScore(false, false, false, true, 1f, 30f, 2000f, 50f, rg, g => true);
                    if (float.IsInfinity(sc) || float.IsNaN(sc) || Math.Abs(sc - (30f + 4f + 1000f + 12f)) > 1e-3f) bad("a zero rainfall divisor gave " + sc);
                }
            }
            catch (Exception ex) { bad("tightening block threw " + ex.GetType().Name + ": " + ex.Message); }
            return fails;
        }

        // ===================================================================== driver

        public static bool Run(double scale, int? oneSeed, string only)
        {
            var sw = Stopwatch.StartNew();
            bool ok = true;
            int N(int n) { return oneSeed.HasValue ? 1 : (int)(n * scale); }
            int S(int baseSeed) { return oneSeed ?? baseSeed; }
            var fam = new (string name, Func<List<string>> run)[]
            {
                ("creche", () => RunFamily("creche", N(4000), S(1), 7919, new[] { "Young", "Tame", "Die", "Destroy", "Sell", "Return", "MotherDies", "Poll", "Setting", "Reload" }, new[] { 10, 3, 2, 1, 1, 3, 2, 6, 1, 2 }, 100, seed => new CrecheWorld(), CrecheStep, 20, 10, 10)),
                ("rot", () => RunFamily("rot", N(3000), S(1), 15485863, new[] { "Add", "Remove", "Ticks", "Days" }, new[] { 4, 3, 10, 1 }, 100, seed => new RotWorld(), RotStepFn, 100, 10, 10)),
                ("flotsam", () => RunFamily("flotsam", N(3000), S(1), 32452843, new[] { "Look", "Recede", "NoAxis", "Amount", "Haul" }, new[] { 12, 3, 1, 1, 2 }, 100, seed => new FlotsamWorld(), FlotsamStepFn, 100, 10, 10)),
                ("pick", () => RunFamily("pick", N(20000), S(1), 49979687, new[] { "Pick" }, new[] { 1 }, 20, seed => (object)null, PickStep, 5000, 1000, 1000)),
                ("units", () => Units(N(1000), S(1))),
            };
            foreach (var f in fam)
            {
                if (only != null && f.name != only) continue;
                long c0 = Cases, s0 = Steps; var t = Stopwatch.StartNew();
                var fails = f.run();
                Console.WriteLine("fuzz " + f.name + ": " + (Cases - c0) + " cases, " + (Steps - s0) + " steps, " + t.Elapsed.TotalSeconds.ToString("F2") + "s, " + (fails.Count == 0 ? "0 failures" : fails.Count + " FAILURES"));
                foreach (var m in fails) Console.WriteLine("FAIL " + m);
                if (fails.Count > 0) ok = false;
            }
            if (only != null && !fam.Any(f => f.name == only)) { Console.WriteLine("FAIL unknown --fuzz-only family: " + only); return false; }
            if (Cases == 0) { Console.WriteLine("FAIL no cases ran (--fuzz-scale too small?); a fuzz that checked nothing is not a pass"); return false; }
            if (only == null && !oneSeed.HasValue && scale >= 1)
            {
                string[] mustSee = { "creche.nulled", "creche.betray", "creche.returned", "creche.heir", "creche.noheir", "rot.done", "flotsam.seed", "flotsam.restock", "pick.ties", "pick.atBound" };
                var missing = mustSee.Where(k => !Stats.ContainsKey(k)).ToList();
                Console.WriteLine("coverage: " + string.Join(" ", mustSee.Select(k => k + "=" + (Stats.TryGetValue(k, out long v) ? v : 0))));
                if (missing.Count > 0) { Console.WriteLine("FAIL the fuzz never reached: " + string.Join(", ", missing)); ok = false; }
            }
            foreach (string i in Info.Distinct()) Console.WriteLine("info " + i);
            Console.WriteLine("miasma fuzz: " + Cases + " cases, " + Steps + " steps, " + sw.Elapsed.TotalSeconds.ToString("F2") + "s total -> " + (ok ? "OK" : "FAILED"));
            return ok;
        }
    }
}
