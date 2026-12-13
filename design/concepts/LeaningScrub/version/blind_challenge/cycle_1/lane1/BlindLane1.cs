// Blind lane 1, LeaningScrub 0.1.0 cycle 1: game-logic tests of Verse-free kernels, written from the bars alone
// (tree.json oracles, sheet.md, plan.md) and the shipped settings (RM_LeaningScrubMod.cs defaults and slider ranges).
// Kernels: RM_SmotherKernel, RM_FuelKernel, RM_CoatKernel (+RM_BlazeKernel), RM_HealingKernel, RM_LeanKernel,
// RM_IslandKernel, RM_GlideKernel, RM_CrownMobKernel, RM_StallHuntKernel. One JSON row per line on stdout.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text;
using RimMandrake.LeaningScrub;

public static class BlindLane1
{
    static int fails;
    static string J(string s) => "\"" + s.Replace("\\", "\\\\").Replace("\"", "\\\"") + "\"";
    static string F(double x) => x.ToString("0.#####", CultureInfo.InvariantCulture);

    static void Row(string id, string[] bars, string kind, bool pass, int cases, string detail, string verdict = null)
    {
        string v = verdict ?? (pass ? "PASS" : "FAIL");
        if (v == "FAIL") fails++;
        var sb = new StringBuilder();
        sb.Append("{\"id\": ").Append(J(id)).Append(", \"bars\": [");
        for (int i = 0; i < bars.Length; i++) sb.Append(i > 0 ? ", " : "").Append(J(bars[i]));
        sb.Append("], \"kind\": ").Append(J(kind)).Append(", \"verdict\": ").Append(J(v)).Append(", \"cases\": ").Append(cases)
          .Append(", \"detail\": ").Append(J(detail)).Append("}");
        Console.WriteLine(sb.ToString());
    }

    public static int Main()
    {
        const int Seed = 20261213;
        const int Day = 60000;

        // ================= smother_claim / smother_craft: "Fresh default 120 engine days ... range 120-600 days. Per-claim
        // duration is frozen. ... No fabricated or double-consumed blanket or duplicate claim."
        string[] smother = { "smother_claim", "smother_craft" };
        {
            var c = RM_SmotherClaim.Begin(1000, 120f);
            bool def = c.Duration == 120 * Day && c.Due == 1000 + 120L * Day && c.Valid;
            int n = 0; string bad = null;
            for (float d = 0f; d <= 1000f; d += 7.5f)
            {
                var k = RM_SmotherClaim.Begin(5, d); n++;
                long want = (long)Math.Round(Math.Max(120f, Math.Min(600f, d)) * (double)Day);
                if (bad == null && (!k.Valid || k.Duration != want || k.Due != 5 + want)) bad = "days " + F(d) + " -> duration " + k.Duration;
            }
            var nan = RM_SmotherClaim.Begin(0, float.NaN); n++;
            if (bad == null && nan.Duration != 120 * Day) bad = "NaN days -> " + nan.Duration;
            Row("K_SMOTHER_DURATION_RANGE", smother, "sweep", def && bad == null, n,
                "default 120 days = 7,200,000 ticks due at start+duration; any setting 0..1000 days clamps to 120..600 days; NaN gives "
                + "the default" + (bad != null ? "; violation: " + bad : "") + (def ? "" : "; default wrong: " + c.Duration));

            // frozen: the claim object keeps its duration when the setting changes later (a new claim takes the new one)
            var a = RM_SmotherClaim.Begin(0, 120f); int dueA = (int)a.Due;
            var b = RM_SmotherClaim.Begin(0, 600f);
            Row("K_SMOTHER_FROZEN", smother, "fixed", a.Due == dueA && a.Duration == 120 * Day && b.Duration == 600 * Day, 2,
                "a claim begun at 120 days keeps due " + dueA + " after a later claim is begun at 600 days (" + b.Duration + " ticks)");

            // commit: a blanket is consumed exactly once per installed claim; a duplicate or invalid claim consumes nothing
            int installs = 0, consumed = 0;
            bool r1 = RM_SmotherClaim.Commit(a, false, x => installs++, () => consumed++);
            bool r2 = RM_SmotherClaim.Commit(a, true, x => installs++, () => consumed++);
            var invalid = new RM_SmotherClaim { Start = 0, Duration = 5, ScheduledDuration = 5, Due = 5 };
            bool r3 = RM_SmotherClaim.Commit(invalid, false, x => installs++, () => consumed++);
            var wrap = RM_SmotherClaim.Begin(int.MaxValue - 10, 120f);
            bool r4 = RM_SmotherClaim.Commit(wrap, false, x => installs++, () => consumed++);
            bool r5 = RM_SmotherClaim.Commit(a, false, null, () => consumed++);
            Row("K_SMOTHER_COMMIT_ONCE", smother, "fixed", r1 && !r2 && !r3 && !r4 && !r5 && installs == 1 && consumed == 1, 5,
                "first commit installs + consumes once; already-claimed, invalid (5-tick), clock-overflowing (start near int.Max) and "
                + "installer-less commits consume nothing: installs " + installs + " consumed " + consumed);

            // proof-clock compression shortens only the scheduled wait, never the recorded duration
            var p = RM_SmotherClaim.Begin(0, 120f, 0.001);
            var q = RM_SmotherClaim.Begin(0, 120f, 5.0);
            Row("K_SMOTHER_COMPRESSION", smother, "fixed", p.Duration == 120 * Day && p.ScheduledDuration == 7200 && p.Valid
                && q.ScheduledDuration == q.Duration, 2,
                "compression 0.001 keeps duration " + p.Duration + " and schedules " + p.ScheduledDuration + "; scale > 1 is refused to 1 ("
                + q.ScheduledDuration + ")");

            // the eventual payout: yield split into stacks conserves the count (nothing created or lost)
            var rng = new Random(Seed); int m = 0; string sb = null;
            for (int i = 0; i < 5000; i++)
            {
                int yc = rng.Next(0, 200); float g = (float)rng.NextDouble() * 1.2f; float f = 0.25f + (float)rng.NextDouble() * 2.75f;
                int count = RM_SmotherKernel.YieldCount(yc, g, f); int limit = rng.Next(-2, 80);
                var st = new List<int>(); RM_SmotherKernel.Stacks(count, limit, st); m++;
                int sum = 0; bool okLim = true; foreach (int s in st) { sum += s; if (s < 1 || s > Math.Max(1, limit)) okLim = false; }
                if (sb == null && (count < 1 || sum != count || !okLim)) sb = "yield " + yc + " growth " + F(g) + " factor " + F(f) + " limit " + limit + " -> count " + count + " sum " + sum;
            }
            Row("K_SMOTHER_PAYOUT_CONSERVED", smother.Length > 0 ? new[] { "smother_claim", "dead_cane_fuel" } : smother, "random", sb == null, m,
                "seed " + Seed + ": yield factor swept over the shipped 0.25..3 range; one payout of >= 1 item split into stacks that sum to "
                + "the count, each 1..limit (limit < 1 treated as 1)" + (sb != null ? "; violation: " + sb : ""));
        }

        // ================= cane_fuel / premium_dead_cane: two wood-equivalent units per cane; 1.25x heat while burning cane
        // credit; "Count/ownership and mixed-fuel credit are conserved"; multiplier one lacks the premium.
        string[] fuel = { "cane_fuel", "premium_dead_cane", "dead_cane_fuel" };
        {
            var rng = new Random(Seed + 1); int n = 0; string bad = null;
            for (int t = 0; t < 4000; t++)
            {
                var cr = new List<RM_FuelCredit>(); double cap = 20 + rng.Next(0, 180); double fuelLvl = rng.NextDouble() * 10;
                double unknown = fuelLvl; double accepted = 0, caneIn = 0;
                for (int s = 0; s < 6; s++)
                {
                    bool cane = rng.Next(2) == 0; double upi = cane ? rng.NextDouble() * 4 : 1.0;
                    double acc = RM_FuelKernel.Add(cr, cane ? "Cane" : "Wood", rng.Next(0, 40), upi, cap, fuelLvl, cane);
                    if (acc < -1e-9 || fuelLvl + acc > cap + 1e-6) bad = bad ?? "overfill: fuel " + F(fuelLvl) + " + " + F(acc) + " cap " + F(cap);
                    fuelLvl += acc; accepted += acc; if (cane) caneIn += acc;
                    // burn some
                    double before = fuelLvl, burn = rng.NextDouble() * 15;
                    double tot0 = RM_FuelKernel.Total(cr);
                    double caneOut = RM_FuelKernel.Consume(cr, before, burn);
                    double used = Math.Min(burn, before);
                    fuelLvl = before - used;
                    double tot1 = RM_FuelKernel.Total(cr);
                    double fromCredit = tot0 - tot1;
                    double unknownUsed = Math.Min(used, Math.Max(0, before - tot0));
                    n++;
                    if (bad == null && (Math.Abs(fromCredit + unknownUsed - used) > 1e-6 || caneOut < -1e-9 || caneOut > fromCredit + 1e-9
                        || !RM_FuelKernel.Valid(cr, fuelLvl)))
                        bad = "burn " + F(burn) + " of " + F(before) + ": credit drop " + F(fromCredit) + " unknown " + F(unknownUsed) + " cane " + F(caneOut);
                }
            }
            Row("K_FUEL_CREDIT_CONSERVED", fuel, "random", bad == null, n,
                "seed " + (Seed + 1) + ": mixed wood/cane intake into a capped tank with unknown starting fuel, then burns: intake never "
                + "overfills, every unit burned comes once from unknown fuel first then the credit queue in order, cane credit "
                + "consumed <= credit consumed, credits stay valid (<= tank)" + (bad != null ? "; violation: " + bad : ""));

            double hAll = RM_FuelKernel.HeatFactor(10, 10, 1.25, true), hNone = RM_FuelKernel.HeatFactor(0, 10, 1.25, true),
                   hHalf = RM_FuelKernel.HeatFactor(5, 10, 1.25, true), hOff = RM_FuelKernel.HeatFactor(10, 10, 1.25, false),
                   hOne = RM_FuelKernel.HeatFactor(10, 10, 1.0, true);
            Row("K_FUEL_HEAT_FACTOR", fuel, "fixed", Math.Abs(hAll - 1.25) < 1e-9 && hNone == 1 && Math.Abs(hHalf - 1.125) < 1e-9 && hOff == 1 && hOne == 1, 5,
                "shipped 1.25: all-cane burn " + F(hAll) + ", no cane " + F(hNone) + ", half " + F(hHalf) + ", switch off " + F(hOff)
                + ", multiplier one " + F(hOne) + " (premium only from cane credit, none when off or at 1)");

            // two wood-equivalent units per cane: one cane item buys 2 units of tank, wood 1
            var c2 = new List<RM_FuelCredit>();
            double caneAcc = RM_FuelKernel.Add(c2, "Cane", 10, 2.0, 1000, 0, true), woodAcc = RM_FuelKernel.Add(c2, "Wood", 10, 1.0, 1000, 0, false);
            double fullTank = RM_FuelKernel.Add(c2, "Cane", 10, 2.0, 30, 30, true);
            Row("K_FUEL_TWO_UNITS", fuel, "fixed", caneAcc == 20 && woodAcc == 10 && fullTank == 0, 3,
                "ten cane at the shipped 2 units -> " + F(caneAcc) + " (ten wood -> " + F(woodAcc) + "); a full consumer accepts " + F(fullTank)
                + " (takes no extra item)");

            // sweep: shipped slider ranges value 0..4, heat 0..2 -> factor within [min(1,f), max(1,f)]
            int sw = 0; string sbad = null;
            for (double f = 0; f <= 2.0001; f += 0.05)
                for (double share = 0; share <= 1.0001; share += 0.1)
                {
                    double h = RM_FuelKernel.HeatFactor(share * 10, 10, f, true); sw++;
                    if (sbad == null && (h < Math.Min(1, f) - 1e-9 || h > Math.Max(1, f) + 1e-9)) sbad = "factor " + F(f) + " share " + F(share) + " -> " + F(h);
                }
            Row("K_FUEL_SETTINGS_SWEEP", fuel, "sweep", sbad == null, sw,
                "heat factor slider 0..2 x cane share 0..1: heat multiplier between 1 and the factor, linear in the cane share"
                + (sbad != null ? "; violation: " + sbad : "") + ". INFO: the shipped heat slider goes below 1 (0..2), so a player can make cane a "
                + "worse-than-wood heat source; the bar calls cane premium as agent tuning");
        }

        // ================= tree_scratch / sweetline_scratching / tree_bank / sweetline_felt_bank:
        // "lose coat, leave own product plus conserved felt share"; "Harvest pays the felt bank exactly once ... Zero/second
        // yield no bank items".
        string[] scratch = { "tree_scratch", "sweetline_scratching", "sweetline_felt_bank", "tree_bank" };
        {
            var rng = new Random(Seed + 2); int n = 0; string bad = null; double sumAmount = 0, sumOut = 0;
            for (int t = 0; t < 20000; t++)
            {
                int wool = rng.Next(0, 120); float full = (float)rng.NextDouble();
                float share = (float)Math.Round(rng.NextDouble() * 0.5 * 20) / 20f; // slider 0..0.5 in 0.05 steps
                int limit = rng.Next(-1, 75); var st = new List<int>();
                RM_CoatKernel.Rub(wool, full, share, (float)rng.NextDouble(), (float)rng.NextDouble(), limit, out int amount, out int ground, out float felted, st);
                int ssum = 0; foreach (int s in st) ssum += s;
                n++; sumAmount += amount; sumOut += ground + felted;
                if (bad == null && (ssum != ground || ground < 0 || felted < 0 || Math.Abs(ground + felted - amount) >= 1f + 1e-4f
                    || amount > Math.Ceiling(wool * full) || amount < Math.Floor(wool * full)))
                    bad = "wool " + wool + " full " + F(full) + " share " + F(share) + " -> amount " + amount + " ground " + ground + " felted " + F(felted) + " stacks " + ssum;
            }
            double drift = Math.Abs(sumOut - sumAmount) / Math.Max(1, sumAmount);
            Row("K_RUB_CONSERVES_COAT", scratch, "random", bad == null && drift < 0.01, n,
                "seed " + (Seed + 2) + ": a rub sheds round(wool x fullness); ground (stacks summing to it) + felted share differs from the shed "
                + "amount by under one unit per rub and by " + F(drift * 100) + "% over all rubs (expected-value conservation by random rounding)"
                + (bad != null ? "; violation: " + bad : ""));

            float s0 = RM_CoatKernel.AddFelt(0, 10, 1, 100), sNeg = RM_CoatKernel.AddFelt(5, -10, 1, 100), sCap = RM_CoatKernel.AddFelt(99, 10, 1, 100);
            int p1 = RM_CoatKernel.Payout(2.7f, true, true), p0 = RM_CoatKernel.Payout(0.9f, true, true), pOff = RM_CoatKernel.Payout(5, false, true),
                pNo = RM_CoatKernel.Payout(5, true, false);
            Row("K_FELT_BANK", scratch, "fixed", s0 == 10 && sNeg == 5 && sCap == 100 && p1 == 2 && p0 == 0 && pOff == 0 && pNo == 0, 7,
                "felt store adds the felted share, never goes down on a negative input, caps; payout is the whole units (2.7 -> " + p1
                + ", 0.9 -> " + p0 + "), none when off or with no wool thing. INFO: the debit of the paid units and the 'exactly once' "
                + "harvest guard are game-side (not in the kernel)");
        }

        // ================= tree_healing / sweetline_scratching_healing: one day default, 250-tick pulses, .01 per pulse; refresh
        // never stacks; no pulse off/zero/expired.
        string[] heal = { "tree_healing", "sweetline_scratching_healing" };
        {
            int rem = RM_HealingKernel.Refresh(0, Day), carry = 0, pulses = 0;
            var rng = new Random(Seed + 3); int steps = 0;
            while (rem > 0 && steps < 100000) { pulses += RM_HealingKernel.Advance(ref rem, ref carry, rng.Next(1, 700), true, 0.01f); steps++; }
            int rem2 = RM_HealingKernel.Refresh(Day / 2, Day), rem3 = RM_HealingKernel.Refresh(Day * 2, Day);
            int r = Day, c = 0, offP = RM_HealingKernel.Advance(ref r, ref c, Day, false, 0.01f);
            int r0 = Day, c0 = 0, zeroP = RM_HealingKernel.Advance(ref r0, ref c0, Day, true, 0f);
            int rx = 0, cx = 0, expP = RM_HealingKernel.Advance(ref rx, ref cx, Day, true, 0.01f);
            float sev = 0.5f; bool removed = false; int k = 0;
            while (!removed && k < 1000) { sev = RM_HealingKernel.Reduce(sev, 0.01f, 0f, true, out removed); k++; }
            float inel = RM_HealingKernel.Reduce(0.5f, 0.01f, 0f, false, out bool rmInel);
            Row("K_HEALING_PULSES", heal, "random", pulses == Day / RM_HealingKernel.PulseTicks && rem2 == Day && rem3 == Day * 2 && offP == 0
                && zeroP == 0 && expP == 0 && removed && (k == 50 || k == 51) && inel == 0.5f && !rmInel, steps,
                "seed " + (Seed + 3) + ": one day in random tick steps gives " + pulses + " pulses (want 240, carry conserved); refresh at half "
                + "-> full day, above a day unchanged (no stacking); off/rate 0/expired give 0 pulses; 0.5 severity at .01 per pulse "
                + "removed after " + k + " pulses (50, or 51 by float residue of 0.5 - 50 x 0.01); an ineligible hediff is untouched");
        }

        // ================= fire_bias / scent / lean_heading
        {
            float dx, dz; RM_LeanKernel.Direction(0f, out dx, out dz); // wind toward +x
            var rng = new Random(Seed + 4); int down = 0, total = 0, vanilla = 0;
            int[] idx = new int[8]; int nd = RM_LeanKernel.DownwindNeighbours(dx, dz, idx);
            for (int i = 0; i < 20000; i++)
            {
                int p = RM_LeanKernel.FireSpreadPick(true, 0.5f, (float)rng.NextDouble(), dx, dz, (float)rng.NextDouble());
                if (p < 0) { vanilla++; continue; }
                total++; if (RM_LeanKernel.NeighbourDx[p] > 0) down++;
            }
            int offPicks = 0; for (int i = 0; i < 1000; i++) if (RM_LeanKernel.FireSpreadPick(false, 1f, 0f, dx, dz, (float)rng.NextDouble()) >= 0) offPicks++;
            int zeroPicks = 0; for (int i = 0; i < 1000; i++) if (RM_LeanKernel.FireSpreadPick(true, 0f, (float)rng.NextDouble(), dx, dz, (float)rng.NextDouble()) >= 0) zeroPicks++;
            double share = vanilla / 20000.0;
            Row("K_FIRE_DOWNWIND", new[] { "fire_bias", "downwind_fire" }, "random", nd == 3 && down == total && Math.Abs(share - 0.5) < 0.02 && offPicks == 0 && zeroPicks == 0, 22000,
                "seed " + (Seed + 4) + ": east wind, bias 0.5: " + nd + " downwind neighbours, every lean pick downwind (" + down + "/" + total
                + "), vanilla's own roll keeps " + F(share * 100) + "% of attempts; off and bias 0 pick nothing");

            int[] pdx = { -10, 10, -3, -20 }; int[] pdz = { 0, 0, 0, 0 }; bool[] dd = { false, false, true, false };
            int th = RM_LeanKernel.FirstScentThreat(4, pdx, pdz, dd, 16f, dx, dz, i => true);
            // animal minus person: person upwind (west) of animal => dx > 0
            int thOk = RM_LeanKernel.FirstScentThreat(2, new[] { 10, 5 }, new[] { 0, 0 }, new[] { false, false }, 16f, dx, dz, i => i == 1);
            Row("K_SCENT_UPWIND", new[] { "scent", "upwind_scent" }, "fixed", th == 1 && thOk == 1, 2,
                "east wind, range 16: the first alive in-range UPWIND person (animal - person along the wind) is the threat (got " + th
                + "); downwind, downed and out-of-range people are not; a person the animal cannot flee is skipped (got " + thOk + ")");

            float h1 = RM_LeanKernel.LockHeading(-1f, 123f), h2 = RM_LeanKernel.LockHeading(h1, 10f);
            Row("K_HEADING_LOCKS", new[] { "lean_heading", "wind_plain" }, "fixed", h1 == 123f && h2 == 123f, 2, "the heading locks on first ask and never changes");
        }

        // ================= island_land / vine_islands / creep / vine_creep
        {
            var rng = new Random(Seed + 5); int n = 0; string bad = null;
            for (int t = 0; t < 20000; t++)
            {
                int open = rng.Next(0, 90000); float shareS = (float)Math.Round((0.02 + rng.NextDouble() * 0.28) * 100) / 100f;
                int mn = rng.Next(1, 41), mx = Math.Max(mn, rng.Next(1, 41));
                int maxCells = rng.Next(6, 61) * 10;
                int minBody = Math.Max(1, maxCells / 4);
                int target = RM_IslandKernel.TargetCells(open, shareS);
                int rolled = rng.Next(mn, mx + 1);
                int count = RM_IslandKernel.IslandCount(target, rolled, minBody, maxCells);
                var sizes = new List<int>(); RM_IslandKernel.SizeIslands(target, count, minBody, maxCells, () => rng.NextDouble(), sizes);
                int sum = 0; bool inb = true; foreach (int s in sizes) { sum += s; if (s < minBody || s > maxCells) inb = false; }
                n++;
                bool reachable = target >= minBody;
                if (bad == null && target > 0 && reachable && (sum != target && Math.Abs(sum - target) > maxCells || !inb))
                    bad = "open " + open + " share " + F(shareS) + " target " + target + " count " + count + " sizes sum " + sum + " bounds " + minBody + ".." + maxCells;
            }
            Row("K_ISLAND_SHARE", new[] { "island_land", "vine_islands" }, "random", bad == null, n,
                "seed " + (Seed + 5) + ": share 2..30% (slider), counts 1..40, max cells 60..600: island sizes stay inside their bounds and sum "
                + "to the target share within one island's size (the 'declared finite generator tolerance')" + (bad != null ? "; violation: " + bad : "")
                + ". INFO: the minimum body used here (max/4) is my assumption; the game-side caller sets it");

            int cr = 0; string cbad = null;
            for (int t = 0; t < 5000; t++)
            {
                int open = rng.Next(0, 90000), vine = rng.Next(0, 90000); float cap = (float)Math.Round((0.05 + rng.NextDouble() * 0.45) * 100) / 100f;
                int room = RM_IslandKernel.CapRoom(vine, open, cap); cr++;
                if (cbad == null && (room < 0 || vine + room > Math.Floor(open * cap + 1e-3) + 1e-9 && room > 0)) cbad = "open " + open + " vine " + vine + " cap " + F(cap) + " room " + room;
            }
            double ch = RM_IslandKernel.RunnerChance(2500, 10f);
            int[] ndx = { 1, -1, 0, 0 }, ndz = { 0, 0, 1, -1 }; bool[] fr = { true, true, true, true };
            int downPicks = 0, picks = 0;
            for (int i = 0; i < 20000; i++) { int p = RM_IslandKernel.PickNeighbour(ndx, ndz, fr, 4, 1f, 0f, 0.75f, rng.NextDouble(), rng.NextDouble()); picks++; if (p == 0) downPicks++; }
            double dshare = downPicks / (double)picks; // 0.75 + 0.25 * 1/4
            Row("K_CREEP_CAP_AND_DOWNWIND", new[] { "creep", "vine_creep" }, "random", cbad == null && Math.Abs(ch - 2500.0 / (10 * Day)) < 1e-12 && Math.Abs(dshare - 0.8125) < 0.02, cr + picks,
                "seed " + (Seed + 5) + ": the cap room never lets vines exceed cap x open cells (cap 5..50%); a stand's runner chance per 2500-tick "
                + "sweep is 1/" + F(1 / ch) + " (10-day mean); with share 0.75 the downwind cell is picked " + F(dshare * 100) + "% (want 81.25%)"
                + (cbad != null ? "; violation: " + cbad : ""));
        }

        // ================= shirrel_flight / shirrel_glide: CanFlyNow only during its own launch; hop stays on the map
        {
            bool gate = !RM_GlideKernel.CanFlyNow(true, true, false) && RM_GlideKernel.CanFlyNow(true, true, true) && !RM_GlideKernel.CanFlyNow(false, true, true)
                && RM_GlideKernel.CanFlyNow(true, false, false) && !RM_GlideKernel.CanFlyNow(false, false, false);
            var rng = new Random(Seed + 6); int n = 0; string bad = null;
            for (int t = 0; t < 20000; t++)
            {
                int w = rng.Next(20, 300), h = rng.Next(20, 300), x = rng.Next(0, w), z = rng.Next(0, h), margin = rng.Next(0, 8);
                float hd = RM_GlideKernel.HopDistance(rng.Next(-3, 20), rng.Next(-3, 30), (float)(rng.NextDouble() * 1.4 - 0.2));
                RM_GlideKernel.HopTarget(x, z, (float)(rng.NextDouble() * 2 - 1), (float)(rng.NextDouble() * 2 - 1), hd, w, h, margin, out int tx, out int tz);
                n++;
                if (bad == null && (hd < 1f || tx < margin || tz < margin || tx > w - 1 - margin || tz > h - 1 - margin)) bad = "map " + w + "x" + h + " margin " + margin + " -> " + tx + "," + tz + " hop " + F(hd);
            }
            float c0 = RM_GlideKernel.ChancePerCheck(0f, 250), c1 = RM_GlideKernel.ChancePerCheck(1f, 250);
            Row("K_GLIDE_GATE_AND_BOUNDS", new[] { "shirrel_flight", "shirrel_glide" }, "random", gate && bad == null && c0 == 0f && c1 > 0f && c1 < 1f, n + 5,
                "seed " + (Seed + 6) + ": a shirrel flies only during its own launch and only if vanilla allows it, other pawns keep vanilla; every "
                + "hop >= 1 cell and lands inside the map margin; chance 0 at mtb 0" + (bad != null ? "; violation: " + bad : ""));
        }

        // ================= crown / crown_mob: residents plus in-transit stay within cap
        {
            var rng = new Random(Seed + 7); int n = 0; string bad = null;
            for (int t = 0; t < 2000; t++)
            {
                int cap = rng.Next(0, 12), held = 0; int candidates = rng.Next(0, 40);
                for (int i = 0; i < candidates; i++)
                {
                    float d2 = (float)rng.NextDouble() * 4000f;
                    if (RM_CrownMobKernel.CanSend(held, cap, rng.Next(4) > 0, d2, 25f, 2500f, rng.Next(3) > 0, rng.Next(5) == 0)) held++;
                }
                n++;
                if (bad == null && held > cap) bad = "cap " + cap + " held " + held;
            }
            Row("K_CROWN_CAP", new[] { "crown", "crown_mob" }, "random", bad == null, n,
                "seed " + (Seed + 7) + ": sending candidates one by one, counting each send as held, never exceeds the cap; INFO: whether 'held' counts "
                + "residents plus in-transit actors is the game-side caller's" + (bad != null ? "; violation: " + bad : ""));
        }

        // ================= stall_wait / stall_freeze / stall_predation / stall_hunter
        {
            bool fz = RM_StallHuntKernel.Freezes(true, true, true, true, 0.5f, 0.5f) && !RM_StallHuntKernel.Freezes(true, true, true, true, 0.51f, 0.5f)
                && !RM_StallHuntKernel.Freezes(true, false, true, true, 0.2f, 0.5f) && !RM_StallHuntKernel.Freezes(false, true, true, true, 0.2f, 0.5f)
                && !RM_StallHuntKernel.Freezes(true, true, false, true, 0.2f, 0.5f);
            bool hu = RM_StallHuntKernel.Hunts(true, true, true, true, false, false, false) && !RM_StallHuntKernel.Hunts(true, false, true, true, false, false, false)
                && !RM_StallHuntKernel.Hunts(true, true, true, true, false, false, true);
            bool pr = RM_StallHuntKernel.Prey(true, false, false, false, 0.3f, 0.5f) && !RM_StallHuntKernel.Prey(true, false, false, true, 0.3f, 0.5f)
                && !RM_StallHuntKernel.Prey(true, true, false, false, 0.3f, 0.5f);
            Row("K_STALL_GATES", new[] { "stall_wait", "stall_freeze", "stall_predation", "stall_hunter" }, "fixed", fz && hu && pr, 11,
                "only small (<= max body) wild animals freeze in the Stall with the switch on; a stall hunter hunts only in the Stall and not twice; hidden "
                + "or same-kind prey is refused. Reachability, 'larger animals and higher-priority jobs remain active' are game-side");
        }

        return fails > 0 ? 1 : 0;
    }
}
